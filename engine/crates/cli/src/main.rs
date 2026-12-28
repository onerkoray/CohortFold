#![forbid(unsafe_code)]
use std::{
    env,
    fs::File,
    io::{self, BufReader, Read, Write},
    process::ExitCode,
};
use zeroleak_core::{
    compile, contract_fingerprint, parse_document, Contract, Policy, ENGINE_VERSION,
    MAX_DOCUMENT_BYTES,
};

const HELP: &str = "ZeroLeak: local data release planner and candidate scanner\nUsage:\n  zeroleak validate <contract.json>\n  zeroleak plan <contract.json> <policy.json>\n  zeroleak plan-stdin (two u32-be length-prefixed documents)\n  zeroleak scan <csv|tsv|semicolon|jsonl|text> <file> [--max-bytes N] [--max-rows N]\n  zeroleak --version\n\nOutput is private aggregate metadata, not a release approval. No network access or data transformation.";
fn read_bounded(path: &str) -> Result<Vec<u8>, &'static str> {
    if !std::fs::metadata(path)
        .map_err(|_| "cannot_open_document")?
        .is_file()
    {
        return Err("not_a_regular_file");
    }
    let f = File::open(path).map_err(|_| "cannot_open_document")?;
    if !f.metadata().map_err(|_| "cannot_read_metadata")?.is_file() {
        return Err("not_a_regular_file");
    }
    let mut buffer = Vec::new();
    f.take((MAX_DOCUMENT_BYTES + 1) as u64)
        .read_to_end(&mut buffer)
        .map_err(|_| "cannot_read_document")?;
    if buffer.len() > MAX_DOCUMENT_BYTES {
        return Err("document_too_large");
    }
    Ok(buffer)
}
fn output(value: &serde_json::Value, stderr: bool) -> io::Result<()> {
    let mut data = serde_json::to_vec_pretty(value)?;
    data.push(b'\n');
    if stderr {
        io::stderr().lock().write_all(&data)
    } else {
        io::stdout().lock().write_all(&data)
    }
}
fn fail(code: &str, exit: u8) -> u8 {
    let _ = output(&serde_json::json!({"status":"error","code":code}), true);
    exit
}
fn scan_command(args: &[&str]) -> u8 {
    use zeroleak_ingest::{Format, Limits, ScanError};
    let [kind, path, extra @ ..] = args else {
        return fail("invalid_usage", 2);
    };
    let format = match *kind {
        "csv" => Format::Csv,
        "tsv" => Format::Tsv,
        "semicolon" => Format::Semicolon,
        "jsonl" => Format::Jsonl,
        "text" => Format::Text,
        _ => return fail("invalid_format", 2),
    };
    let mut limits = Limits::default();
    if extra.len() % 2 != 0 {
        return fail("invalid_usage", 2);
    }
    let mut seen = std::collections::BTreeSet::new();
    for c in extra.chunks_exact(2) {
        if !seen.insert(c[0]) {
            return fail("duplicate_option", 2);
        }
        let Ok(n) = c[1].parse::<u64>() else {
            return fail("invalid_limit", 2);
        };
        match c[0] {
            "--max-bytes" => limits.input_bytes = n,
            "--max-rows" => limits.rows = n,
            "--max-row-bytes" => {
                let Ok(n) = usize::try_from(n) else {
                    return fail("invalid_limit", 2);
                };
                limits.row_bytes = n;
            }
            "--max-cell-bytes" => {
                let Ok(n) = usize::try_from(n) else {
                    return fail("invalid_limit", 2);
                };
                limits.cell_bytes = n;
            }
            "--max-columns" => {
                let Ok(n) = usize::try_from(n) else {
                    return fail("invalid_limit", 2);
                };
                limits.columns = n;
            }
            _ => return fail("invalid_usage", 2),
        }
    }
    let Ok(meta) = std::fs::metadata(path) else {
        return fail("cannot_open_document", 2);
    };
    if !meta.is_file() {
        return fail("not_a_regular_file", 2);
    }
    if meta.len() > limits.input_bytes {
        return fail("input_byte_limit", 1);
    }
    let Ok(file) = File::open(path) else {
        return fail("cannot_open_document", 2);
    };
    if !file.metadata().is_ok_and(|m| m.is_file()) {
        return fail("not_a_regular_file", 2);
    }
    match zeroleak_ingest::scan(
        BufReader::with_capacity(64 * 1024, file),
        format,
        limits,
        &zeroleak_detect::Detector::new(),
    ) {
        Ok(report) => match serde_json::to_value(report) {
            Ok(v) => {
                if output(&v, false).is_ok() {
                    0
                } else {
                    3
                }
            }
            Err(_) => fail("serialization_failure", 3),
        },
        Err(e) => fail(
            e.code(),
            if matches!(e, ScanError::Io | ScanError::InvalidLimits) {
                2
            } else {
                1
            },
        ),
    }
}
// Read two bounded frames over a private pipe. No plaintext staging files.
fn read_pair(mut source: impl Read) -> io::Result<[Vec<u8>; 2]> {
    let mut docs = [Vec::new(), Vec::new()];
    for doc in &mut docs {
        let mut len = [0; 4];
        source.read_exact(&mut len)?;
        let size = u32::from_be_bytes(len) as usize;
        if size == 0 || size > MAX_DOCUMENT_BYTES {
            return Err(io::ErrorKind::InvalidData.into());
        }
        doc.resize(size, 0);
        source.read_exact(doc)?;
    }
    if source.read(&mut [0])? != 0 {
        return Err(io::ErrorKind::InvalidData.into());
    }
    Ok(docs)
}

fn run() -> u8 {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let Some(args) = args.iter().map(|a| a.to_str()).collect::<Option<Vec<_>>>() else {
        return fail("invalid_argument_encoding", 2);
    };
    if args.first() == Some(&"scan") {
        return scan_command(&args[1..]);
    }
    match args.as_slice() {
        ["--version"] => {
            println!("{ENGINE_VERSION}");
            0
        }
        ["--help"] | ["-h"] => {
            println!("{HELP}");
            0
        }
        ["validate", _] | ["plan", _, _] | ["plan-stdin"] => {
            let (bytes, piped_policy) = if args[0] == "plan-stdin" {
                match read_pair(io::stdin().lock()) {
                    Ok([c, p]) => (c, Some(p)),
                    Err(_) => return fail("invalid_plan_frames", 2),
                }
            } else {
                (
                    match read_bounded(args[1]) {
                        Ok(v) => v,
                        Err(code) => return fail(code, 2),
                    },
                    None,
                )
            };
            let c: Contract = match parse_document(&bytes) {
                Ok(v) => v,
                Err(e) => return fail(&e.to_string(), 2),
            };
            if args[0] != "validate" {
                let bytes = match piped_policy.map_or_else(|| read_bounded(args[2]), Ok) {
                    Ok(v) => v,
                    Err(code) => return fail(code, 2),
                };
                let p: Policy = match parse_document(&bytes) {
                    Ok(v) => v,
                    Err(e) => return fail(&e.to_string(), 2),
                };
                match compile(&c, &p) {
                    Ok(plan) => match serde_json::to_value(plan) {
                        Ok(v) => {
                            if output(&v, false).is_ok() {
                                0
                            } else {
                                3
                            }
                        }
                        Err(_) => fail("serialization_failure", 3),
                    },
                    Err(e) => {
                        let _ = output(
                            &serde_json::json!({"status":"rejected","diagnostics":e}),
                            true,
                        );
                        1
                    }
                }
            } else {
                match contract_fingerprint(&c) {
                    Ok(digest) => {
                        if output(
                            &serde_json::json!({"status":"metadata_valid","records_checked":false,"contract_digest":digest}),
                            false,
                        )
                        .is_ok()
                        {
                            0
                        } else {
                            3
                        }
                    }
                    Err(e) => {
                        let _ = output(
                            &serde_json::json!({"status":"rejected","diagnostics":e}),
                            true,
                        );
                        1
                    }
                }
            }
        }
        _ => fail("invalid_usage", 2),
    }
}
fn main() -> ExitCode {
    ExitCode::from(run())
}

#[cfg(test)]
mod input_tests {
    use super::*;
    #[test]
    fn framed_input_exact() {
        let data = [0, 0, 0, 1, 1, 0, 0, 0, 2, 2, 3];
        assert_eq!(read_pair(&data[..]).unwrap(), [vec![1], vec![2, 3]]);
    }
    #[test]
    fn framed_input_rejects_every_truncation() {
        let data = [0, 0, 0, 1, 1, 0, 0, 0, 2, 2, 3];
        for i in 0..data.len() {
            assert!(read_pair(&data[..i]).is_err());
        }
    }
    #[test]
    fn framed_input_rejects_empty_oversize_and_trailing() {
        assert!(read_pair(&[0, 0, 0, 0][..]).is_err());
        assert!(read_pair(&[255, 255, 255, 255][..]).is_err());
        assert!(read_pair(&[0, 0, 0, 1, 1, 0, 0, 0, 1, 2, 3][..]).is_err());
    }
}
