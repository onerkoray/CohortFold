//! Bounded streaming ingestion, reporting only aggregate candidate counts.
#![forbid(unsafe_code)]
mod csv;
use serde::Serialize;
use serde_json::Value;
use std::{
    collections::{BTreeMap, BTreeSet},
    io::BufRead,
};
use zeroleak_detect::{DetectError, Detector, Evidence, Kind, MAX_CELL_BYTES, PROFILE_VERSION};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Format {
    Csv,
    Tsv,
    Semicolon,
    Jsonl,
    Text,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub struct Limits {
    pub input_bytes: u64,
    pub rows: u64,
    pub row_bytes: usize,
    pub cell_bytes: usize,
    pub columns: usize,
}
impl Default for Limits {
    fn default() -> Self {
        Self {
            input_bytes: 1024 * 1024 * 1024,
            rows: 10_000_000,
            row_bytes: 1024 * 1024,
            cell_bytes: MAX_CELL_BYTES,
            columns: 4096,
        }
    }
}
impl Limits {
    fn valid(self) -> bool {
        self.input_bytes > 0
            && self.input_bytes <= 64 * 1024 * 1024 * 1024
            && self.rows > 0
            && self.rows <= 100_000_000
            && self.row_bytes > 0
            && self.row_bytes <= 1024 * 1024
            && self.cell_bytes > 0
            && self.cell_bytes <= MAX_CELL_BYTES
            && self.cell_bytes <= self.row_bytes
            && self.columns > 0
            && self.columns <= 4096
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ScanError {
    Io,
    InvalidLimits,
    InputLimit,
    RowLimit,
    RowBytesLimit,
    CellLimit,
    ColumnLimit,
    InvalidUtf8,
    InvalidCsv,
    EmptyCsv,
    DuplicateHeader,
    EmptyHeader,
    RaggedCsv,
    InvalidJsonl,
    NestedJson,
    HeaderLimit,
    NormalizationLimit,
    CounterOverflow,
}
impl ScanError {
    pub fn code(self) -> &'static str {
        match self {
            Self::Io => "input_read_failed",
            Self::InvalidLimits => "invalid_limits",
            Self::InputLimit => "input_byte_limit",
            Self::RowLimit => "row_limit",
            Self::RowBytesLimit => "row_byte_limit",
            Self::CellLimit => "cell_byte_limit",
            Self::ColumnLimit => "column_limit",
            Self::InvalidUtf8 => "invalid_utf8",
            Self::InvalidCsv => "invalid_csv",
            Self::EmptyCsv => "empty_csv",
            Self::DuplicateHeader => "duplicate_header",
            Self::EmptyHeader => "empty_header",
            Self::RaggedCsv => "ragged_csv",
            Self::InvalidJsonl => "invalid_or_duplicate_jsonl",
            Self::NestedJson => "unsupported_nested_jsonl",
            Self::HeaderLimit => "header_byte_limit",
            Self::NormalizationLimit => "normalized_cell_limit",
            Self::CounterOverflow => "counter_overflow",
        }
    }
}
impl std::fmt::Display for ScanError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.code())
    }
}
impl std::error::Error for ScanError {}
impl From<DetectError> for ScanError {
    fn from(e: DetectError) -> Self {
        match e {
            DetectError::CellTooLarge => Self::CellLimit,
            DetectError::NormalizedTooLarge => Self::NormalizationLimit,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Default)]
pub struct Counts {
    pub context: u64,
    pub pattern: u64,
    pub format: u64,
    pub checksum: u64,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Report {
    pub schema_version: u32,
    pub detector_profile: String,
    pub status: &'static str,
    pub format: Format,
    pub limits: Limits,
    pub input_bytes: u64,
    pub rows: u64,
    pub fields_scanned: u64,
    pub value_cells: u64,
    pub null_cells: u64,
    pub candidates: BTreeMap<Kind, Counts>,
    pub limitations: Vec<&'static str>,
}
impl Report {
    fn new(format: Format, limits: Limits) -> Self {
        Self{schema_version:1,detector_profile:PROFILE_VERSION.into(),status:"scan_completed_not_release_approval",
            format,limits,input_bytes:0,rows:0,fields_scanned:0,value_cells:0,null_cells:0,candidates:BTreeMap::new(),
            limitations:vec!["Candidate counts per field and category, not unique people or match spans.",
                "Context signals may include malformed identifiers; checksum/format resemblance does not prove issuance.",
                "No names, addresses, identifiers, paths, raw values, hashes, or row locations are emitted.",
                "No complete PII coverage, anonymity guarantee, transformation, or release approval. Counts themselves may be sensitive."]}
    }
    fn add_row(&mut self) -> Result<(), ScanError> {
        if self.rows >= self.limits.rows {
            return Err(ScanError::RowLimit);
        }
        self.rows += 1;
        Ok(())
    }
    fn inspect(
        &mut self,
        d: &Detector,
        s: &str,
        h: Option<Kind>,
        value: bool,
    ) -> Result<(), ScanError> {
        if s.len() > self.limits.cell_bytes {
            return Err(ScanError::CellLimit);
        }
        self.fields_scanned = self
            .fields_scanned
            .checked_add(1)
            .ok_or(ScanError::CounterOverflow)?;
        if value {
            self.value_cells = self
                .value_cells
                .checked_add(1)
                .ok_or(ScanError::CounterOverflow)?
        }
        for (k, e) in d.scan(s, h)?.0 {
            let c = self.candidates.entry(k).or_default();
            let v = match e {
                Evidence::Context => &mut c.context,
                Evidence::Pattern => &mut c.pattern,
                Evidence::Format => &mut c.format,
                Evidence::Checksum => &mut c.checksum,
            };
            *v = v.checked_add(1).ok_or(ScanError::CounterOverflow)?;
        }
        Ok(())
    }
}

struct Input<R: BufRead> {
    reader: R,
    total: u64,
    cap: u64,
}
impl<R: BufRead> Input<R> {
    fn byte(&mut self) -> Result<Option<u8>, ScanError> {
        let data = self.reader.fill_buf().map_err(|_| ScanError::Io)?;
        let Some(&b) = data.first() else {
            return Ok(None);
        };
        if self.total >= self.cap {
            return Err(ScanError::InputLimit);
        }
        self.reader.consume(1);
        self.total += 1;
        Ok(Some(b))
    }
    /// Reads at most row_bytes + a fixed reader buffer; never read_line/read_until unbounded.
    fn line(&mut self, cap: usize) -> Result<Option<Vec<u8>>, ScanError> {
        let mut out = Vec::new();
        loop {
            let b = self.reader.fill_buf().map_err(|_| ScanError::Io)?;
            if b.is_empty() {
                return if out.is_empty() {
                    Ok(None)
                } else {
                    Ok(Some(out))
                };
            }
            let newline = b.iter().position(|x| *x == b'\n');
            let n = newline.map_or(b.len(), |i| i + 1);
            if self.total + n as u64 > self.cap {
                return Err(ScanError::InputLimit);
            }
            if out.len() + n > cap {
                return Err(ScanError::RowBytesLimit);
            }
            out.extend_from_slice(&b[..n]);
            self.reader.consume(n);
            self.total += n as u64;
            if newline.is_some() {
                return Ok(Some(out));
            }
        }
    }
}
fn utf8(b: &[u8]) -> Result<&str, ScanError> {
    std::str::from_utf8(b).map_err(|_| ScanError::InvalidUtf8)
}
fn strip_line_end(b: &mut Vec<u8>) {
    if b.last() == Some(&b'\n') {
        b.pop();
        if b.last() == Some(&b'\r') {
            b.pop();
        }
    }
}

/// No partial report escapes on any malformed record, resource limit, or IO failure.
pub fn scan<R: BufRead>(
    reader: R,
    format: Format,
    limits: Limits,
    detector: &Detector,
) -> Result<Report, ScanError> {
    if !limits.valid() {
        return Err(ScanError::InvalidLimits);
    }
    let mut input = Input {
        reader,
        total: 0,
        cap: limits.input_bytes,
    };
    let mut report = Report::new(format, limits);
    match format {
        Format::Csv | Format::Tsv | Format::Semicolon => {
            let delimiter = match format {
                Format::Csv => b',',
                Format::Tsv => b'\t',
                _ => b';',
            };
            let mut parser = csv::Parser::new(&mut input, limits, delimiter);
            let header = parser.record()?.ok_or(ScanError::EmptyCsv)?;
            let mut seen = BTreeSet::new();
            let mut hints = Vec::with_capacity(header.len());
            for (i, b) in header.iter().enumerate() {
                let mut s = utf8(b)?;
                if i == 0 {
                    s = s.strip_prefix('\u{feff}').unwrap_or(s)
                }
                if s.len() > 256 {
                    return Err(ScanError::HeaderLimit);
                }
                if s.trim().is_empty() {
                    return Err(ScanError::EmptyHeader);
                }
                // Exact decoded headers; no merging of fields or implicit case normalization.
                if !seen.insert(s) {
                    return Err(ScanError::DuplicateHeader);
                }
                hints.push(zeroleak_detect::hint(s));
                report.inspect(detector, s, None, false)?;
            }
            while let Some(row) = parser.record()? {
                if row.len() != hints.len() {
                    return Err(ScanError::RaggedCsv);
                }
                report.add_row()?;
                for (b, h) in row.iter().zip(hints.iter()) {
                    report.inspect(detector, utf8(b)?, *h, true)?;
                }
            }
        }
        Format::Jsonl | Format::Text => {
            while let Some(mut line) = input.line(limits.row_bytes)? {
                report.add_row()?;
                strip_line_end(&mut line);
                let mut s = utf8(&line)?;
                if report.rows == 1 {
                    s = s.strip_prefix('\u{feff}').unwrap_or(s)
                }
                if format == Format::Text {
                    report.inspect(detector, s, None, true)?;
                } else {
                    // The strict core decoder rejects duplicate decoded object keys and excessive nesting.
                    let value: Value = zeroleak_core::parse_document(s.as_bytes())
                        .map_err(|_| ScanError::InvalidJsonl)?;
                    let Value::Object(object) = value else {
                        return Err(ScanError::InvalidJsonl);
                    };
                    if object.len() > limits.columns {
                        return Err(ScanError::ColumnLimit);
                    }
                    for (key, value) in object {
                        if key.len() > 256 {
                            return Err(ScanError::HeaderLimit);
                        }
                        report.inspect(detector, &key, None, false)?;
                        let h = zeroleak_detect::hint(&key);
                        match value {
                            Value::String(s) => report.inspect(detector, &s, h, true)?,
                            Value::Number(n) => {
                                report.inspect(detector, &n.to_string(), h, true)?
                            }
                            Value::Bool(b) => report.inspect(
                                detector,
                                if b { "true" } else { "false" },
                                h,
                                true,
                            )?,
                            Value::Null => {
                                report.null_cells += 1;
                            }
                            _ => return Err(ScanError::NestedJson),
                        }
                    }
                }
            }
        }
    }
    report.input_bytes = input.total;
    Ok(report)
}
