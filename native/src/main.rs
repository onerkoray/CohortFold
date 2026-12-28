#![forbid(unsafe_code)]
use cohortfold_risk::{histogram, Counter, Domain, Row, BATCH, MAX_ROWS};
use std::{
    env,
    io::{self, Read},
    time::Instant,
};
fn word(r: &mut impl Read) -> Result<u32, ()> {
    let mut b = [0; 4];
    r.read_exact(&mut b).map_err(|_| ())?;
    Ok(u32::from_le_bytes(b))
}
fn eof(r: &mut impl Read) -> Result<(), ()> {
    if r.read(&mut [0]).map_err(|_| ())? == 0 {
        Ok(())
    } else {
        Err(())
    }
}
fn run() -> Result<(), ()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let (threads, reference, reps) = match args.as_slice() {
        [] => (1, false, 0),
        [op, t] if op == "--threads" => (t.parse().map_err(|_| ())?, false, 0),
        [op, mode, n] if op == "--bench" && matches!(mode.as_str(), "hash" | "auto") => {
            let k: usize = n.parse().map_err(|_| ())?;
            if !(1..=100).contains(&k) {
                return Err(());
            }
            (1, mode == "hash", k)
        }
        _ => return Err(()),
    };
    let mut reader = io::stdin().lock();
    if word(&mut reader)? != u32::from_le_bytes(*b"CFR1") {
        return Err(());
    }
    let domain = Domain::new(word(&mut reader)?, word(&mut reader)?).map_err(|_| ())?;
    let n = word(&mut reader)? as usize;
    if !(1..=MAX_ROWS).contains(&n) || reps > 0 && n > BATCH {
        return Err(());
    }
    let mut counter = Counter::new(domain, threads, reference).map_err(|_| ())?;
    let mut buf = vec![0; 8 * n.min(BATCH)];
    let mut rows: Vec<Row> = Vec::with_capacity(n.min(BATCH));
    for start in (0..n).step_by(BATCH) {
        let data = &mut buf[..8 * (n - start).min(BATCH)];
        reader.read_exact(data).map_err(|_| ())?;
        rows.clear();
        for bytes in data.chunks_exact(8) {
            rows.push([
                u32::from_le_bytes(bytes[..4].try_into().map_err(|_| ())?),
                u32::from_le_bytes(bytes[4..].try_into().map_err(|_| ())?),
            ]);
        }
        if reps == 0 {
            counter.update(&rows).map_err(|_| ())?
        }
    }
    eof(&mut reader)?;
    let mut ns = Vec::new();
    let hist = if reps == 0 {
        counter.finish().map_err(|_| ())?
    } else {
        let mut last = None;
        for i in 0..(10 + reps) {
            let start = Instant::now();
            let h = histogram(std::hint::black_box(&rows), domain, 1, reference).map_err(|_| ())?;
            let elapsed = start.elapsed().as_nanos();
            if i >= 10 {
                ns.push(elapsed)
            }
            if last.as_ref().is_some_and(|v| v != &h) {
                return Err(());
            }
            last = Some(h);
        }
        last.ok_or(())?
    };
    let bins: Vec<_> = hist.iter().flat_map(|&(a, b)| [a, b]).collect();
    println!("{{\"rows\":{n},\"bins\":{bins:?},\"ns\":{ns:?}}}");
    Ok(())
}
fn main() {
    if run().is_err() {
        eprintln!("invalid input or resource limit");
        std::process::exit(2)
    }
}
