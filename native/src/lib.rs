#![forbid(unsafe_code)]
//! Bounded equivalence-class histograms for two dictionary-coded quasi-identifiers.
use std::collections::{BTreeMap, HashMap};
use std::thread;

pub const MAX_ROWS: usize = 10_000_000;
pub const MAX_CLASSES: usize = 1_000_000;
const DENSE: usize = 262_144;
pub const BATCH: usize = 262_144;
pub type Row = [u32; 2];
pub type Histogram = Vec<(u32, u32)>;

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Bounds,
    Empty,
    Capacity,
    Worker,
}
#[derive(Clone, Copy)]
pub struct Domain {
    a: u32,
    b: u32,
}
impl Domain {
    pub fn new(a: u32, b: u32) -> Result<Self, Error> {
        if a == 0 || b == 0 || a as usize > MAX_ROWS || b as usize > MAX_ROWS {
            return Err(Error::Bounds);
        }
        Ok(Self { a, b })
    }
    fn cells(self) -> Option<usize> {
        (self.a as usize)
            .checked_mul(self.b as usize)
            .filter(|&n| n <= DENSE)
    }
}
enum Counts {
    Dense(Vec<u32>),
    Sparse(HashMap<Row, u32>),
}
impl Counts {
    fn new(domain: Domain, reference: bool) -> Self {
        if !reference {
            if let Some(n) = domain.cells() {
                return Self::Dense(vec![0; n]);
            }
        }
        Self::Sparse(HashMap::new())
    }
    fn add(&mut self, domain: Domain, rows: &[Row]) -> Result<(), Error> {
        match self {
            Self::Dense(v) => {
                for &[a, b] in rows {
                    if a >= domain.a || b >= domain.b {
                        return Err(Error::Bounds);
                    }
                    v[a as usize * domain.b as usize + b as usize] += 1;
                }
            }
            Self::Sparse(map) => {
                for &key in rows {
                    if key[0] >= domain.a || key[1] >= domain.b {
                        return Err(Error::Bounds);
                    }
                    *map.entry(key).or_default() += 1;
                    if map.len() > MAX_CLASSES {
                        return Err(Error::Capacity);
                    }
                }
            }
        }
        Ok(())
    }
    fn merge(&mut self, other: Self) -> Result<(), Error> {
        match (self, other) {
            (Self::Dense(a), Self::Dense(b)) => {
                for (x, y) in a.iter_mut().zip(b) {
                    *x += y
                }
            }
            (Self::Sparse(a), Self::Sparse(b)) => {
                for (k, v) in b {
                    *a.entry(k).or_default() += v;
                    if a.len() > MAX_CLASSES {
                        return Err(Error::Capacity);
                    }
                }
            }
            _ => return Err(Error::Worker),
        }
        Ok(())
    }
    fn finish(self) -> Histogram {
        let mut hist = BTreeMap::new();
        let mut count = |x| {
            if x != 0 {
                *hist.entry(x).or_insert(0u32) += 1
            }
        };
        match self {
            Self::Dense(v) => v.into_iter().for_each(&mut count),
            Self::Sparse(m) => m.into_values().for_each(&mut count),
        }
        hist.into_iter().collect()
    }
}
/// A failed update discards state. No partial histogram can be recovered.
pub struct Counter {
    domain: Domain,
    counts: Option<Counts>,
    n: usize,
    threads: usize,
    reference: bool,
}
impl Counter {
    pub fn new(domain: Domain, threads: usize, reference: bool) -> Result<Self, Error> {
        if !(1..=8).contains(&threads) {
            return Err(Error::Bounds);
        }
        Ok(Self {
            domain,
            counts: Some(Counts::new(domain, reference)),
            n: 0,
            threads,
            reference,
        })
    }
    pub fn update(&mut self, rows: &[Row]) -> Result<(), Error> {
        let mut counts = self.counts.take().ok_or(Error::Bounds)?;
        if rows.len() > MAX_ROWS - self.n {
            return Err(Error::Capacity);
        }
        for batch in rows.chunks(BATCH) {
            if self.threads == 1 || batch.len() < 65_536 {
                counts.add(self.domain, batch)?;
            } else {
                let domain = self.domain;
                let reference = self.reference;
                thread::scope(|scope| {
                    let mut jobs = Vec::new();
                    for chunk in batch.chunks(batch.len().div_ceil(self.threads)) {
                        let job = thread::Builder::new()
                            .spawn_scoped(scope, move || {
                                let mut local = Counts::new(domain, reference);
                                local.add(domain, chunk)?;
                                Ok(local)
                            })
                            .map_err(|_| Error::Worker)?;
                        jobs.push(job);
                    }
                    for job in jobs {
                        counts.merge(job.join().map_err(|_| Error::Worker)??)?;
                    }
                    Ok::<(), Error>(())
                })?;
            }
        }
        self.n += rows.len();
        self.counts = Some(counts);
        Ok(())
    }
    pub fn finish(self) -> Result<Histogram, Error> {
        let counts = self.counts.ok_or(Error::Bounds)?;
        if self.n == 0 {
            return Err(Error::Empty);
        }
        Ok(counts.finish())
    }
}
pub fn histogram(
    rows: &[Row],
    domain: Domain,
    threads: usize,
    reference: bool,
) -> Result<Histogram, Error> {
    let mut c = Counter::new(domain, threads, reference)?;
    c.update(rows)?;
    c.finish()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exhaustive() {
        for mut code in 0..4096 {
            let mut r = [[0, 0]; 6];
            for x in &mut r {
                *x = [code % 2, code / 2 % 2];
                code /= 4;
            }
            let d = Domain::new(2, 2).unwrap();
            assert_eq!(histogram(&r, d, 1, false), histogram(&r, d, 1, true));
        }
    }
    #[test]
    fn parallel_sparse_and_dense() {
        let rows: Vec<_> = (0..BATCH + 70003)
            .map(|i| [(i % 29) as u32, (i % 11) as u32])
            .collect();
        for d in [
            Domain::new(29, 11).unwrap(),
            Domain::new(90000, 50000).unwrap(),
        ] {
            let baseline = histogram(&rows, d, 1, true).unwrap();
            for workers in [1, 2, 4, 8] {
                assert_eq!(histogram(&rows, d, workers, false).unwrap(), baseline);
            }
        }
    }
    #[test]
    fn invalid_update_fails_closed() {
        let d = Domain::new(1, 2).unwrap();
        let mut c = Counter::new(d, 1, false).unwrap();
        c.update(&[[0, 1]]).unwrap();
        assert!(c.update(&[[0, 2]]).is_err());
        assert!(c.finish().is_err());
        assert!(Counter::new(d, 9, false).is_err());
        assert!(Domain::new(0, 1).is_err());
        assert_eq!(histogram(&[], d, 1, false), Err(Error::Empty));
    }
    #[test]
    fn capacity() {
        let d = Domain::new(2_000_000, 1).unwrap();
        let rows: Vec<Row> = (0..=MAX_CLASSES as u32).map(|i| [i, 0]).collect();
        assert_eq!(histogram(&rows, d, 1, false), Err(Error::Capacity));
    }
}
