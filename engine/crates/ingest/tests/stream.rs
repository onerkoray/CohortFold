use std::io::{BufReader, Cursor, Read};
use std::sync::OnceLock;
use zeroleak_detect::{Detector, Kind};
use zeroleak_ingest::{scan, Format, Limits, Report, ScanError};
fn d() -> &'static Detector {
    static D: OnceLock<Detector> = OnceLock::new();
    D.get_or_init(Detector::new)
}
fn run(b: &[u8], f: Format) -> Result<Report, ScanError> {
    scan(Cursor::new(b), f, Limits::default(), d())
}
#[test]
fn csv_quotes_escapes_multiline_and_crlf() {
    let s = b"email,note\r\n\"synthetic@example.test\",\"line1\r\nline2 \"\"quoted\"\"\"\r\n";
    let r = run(s, Format::Csv).unwrap();
    assert_eq!(r.rows, 1);
    assert_eq!(r.value_cells, 2);
    assert_eq!(r.input_bytes, s.len() as u64);
    assert_eq!(r.candidates[&Kind::Email].pattern, 1);
}
#[test]
fn crlf_and_final_no_newline() {
    assert_eq!(run(b"x,y\r\na,b", Format::Csv).unwrap().rows, 1)
}
#[test]
fn utf8_bom_quoted_header() {
    let s = "\u{feff}\"email\",v\nhello@example.test,x";
    assert_eq!(run(s.as_bytes(), Format::Csv).unwrap().rows, 1)
}
#[test]
fn delimited_formats() {
    assert_eq!(
        run(b"a;b\nx;y\n", Format::Semicolon).unwrap().value_cells,
        2
    );
    assert_eq!(run(b"a\tb\nx\ty\n", Format::Tsv).unwrap().value_cells, 2);
}
#[test]
fn trailing_empty_fields() {
    let r = run(b"a,b\nx,\n", Format::Csv).unwrap();
    assert_eq!(r.value_cells, 2)
}
#[test]
fn csv_malformed_rejected() {
    for b in [
        &b"a\n\"not closed"[..],
        &b"a\nun\"quoted\n"[..],
        &b"a\n\"closed\"bad\n"[..],
        &b"a\rx"[..],
    ] {
        assert_eq!(run(b, Format::Csv), Err(ScanError::InvalidCsv));
    }
}
#[test]
fn ragged_and_duplicate_headers_rejected() {
    assert_eq!(run(b"a,b\nx\n", Format::Csv), Err(ScanError::RaggedCsv));
    assert_eq!(
        run(b"a,a\nx,y\n", Format::Csv),
        Err(ScanError::DuplicateHeader)
    );
    assert_eq!(run(b",b\nx,y\n", Format::Csv), Err(ScanError::EmptyHeader));
}
#[test]
fn invalid_utf8_rejected() {
    assert_eq!(run(b"a\n\xff\n", Format::Csv), Err(ScanError::InvalidUtf8));
    assert_eq!(run(b"\xff\n", Format::Text), Err(ScanError::InvalidUtf8));
}
#[test]
fn jsonl_flat_dynamic_keys_and_scalar_types() {
    let b = b"{\"email\":\"x@example.test\",\"other\":null}\n{\"x\":12,\"is\":true}\n";
    let r = run(b, Format::Jsonl).unwrap();
    assert_eq!(r.rows, 2);
    assert_eq!(r.value_cells, 3);
    assert_eq!(r.null_cells, 1);
    assert_eq!(r.fields_scanned, 7);
    assert_eq!(r.candidates[&Kind::Email].pattern, 1)
}
#[test]
fn jsonl_duplicate_and_escaped_duplicate_rejected() {
    for b in [
        br#"{"x":1,"x":2}"#.as_slice(),
        br#"{"x":1,"\u0078":2}"#.as_slice(),
    ] {
        assert_eq!(run(b, Format::Jsonl), Err(ScanError::InvalidJsonl));
    }
}
#[test]
fn jsonl_nested_and_blank_fail_closed() {
    assert_eq!(
        run(br#"{"x":{"email":"x@example.test"}}"#, Format::Jsonl),
        Err(ScanError::NestedJson)
    );
    assert_eq!(run(b"\n", Format::Jsonl), Err(ScanError::InvalidJsonl));
    assert_eq!(run(b"[]", Format::Jsonl), Err(ScanError::InvalidJsonl))
}
#[test]
fn scan_key_names_but_never_report_them() {
    let r = run(br#"{"CANARY@example.test":"value"}"#, Format::Jsonl).unwrap();
    assert_eq!(r.candidates[&Kind::Email].pattern, 1);
    assert!(!serde_json::to_string(&r).unwrap().contains("CANARY"));
}
#[test]
fn report_contains_counts_not_raw_data() {
    let r = run(
        b"email,api_key\nCANARY_UNIQUE@example.test,CANARY_PRIVATE_VALUE",
        Format::Csv,
    )
    .unwrap();
    let out = serde_json::to_string(&r).unwrap();
    assert!(!out.contains("CANARY"));
    assert!(!out.contains("example.test"));
    assert_eq!(r.candidates[&Kind::SecretMarker].context, 1);
}
#[test]
fn row_and_input_exact_limits() {
    let b = b"a\nx\n";
    let mut limits = Limits {
        rows: 1,
        input_bytes: b.len() as u64,
        ..Limits::default()
    };
    assert_eq!(
        scan(Cursor::new(b), Format::Csv, limits, d()).unwrap().rows,
        1
    );
    limits.input_bytes -= 1;
    assert_eq!(
        scan(Cursor::new(b), Format::Csv, limits, d()),
        Err(ScanError::InputLimit)
    );
    limits.input_bytes = 99;
    assert_eq!(
        scan(Cursor::new(b"a\nx\ny\n"), Format::Csv, limits, d()),
        Err(ScanError::RowLimit)
    );
}
#[test]
fn bounded_fields_and_rows() {
    let limits = Limits {
        row_bytes: 16,
        cell_bytes: 8,
        ..Limits::default()
    };
    assert_eq!(
        scan(Cursor::new(b"a\n123456789\n"), Format::Csv, limits, d()),
        Err(ScanError::CellLimit)
    );
    assert_eq!(
        scan(
            Cursor::new(b"12345678901234567\n"),
            Format::Text,
            limits,
            d()
        ),
        Err(ScanError::RowBytesLimit)
    );
    assert_eq!(
        scan(
            Cursor::new(b"a,b,c\n1234567,1234567,1\n"),
            Format::Csv,
            limits,
            d()
        ),
        Err(ScanError::RowBytesLimit)
    );
}
#[test]
fn column_limit() {
    let limits = Limits {
        columns: 2,
        ..Limits::default()
    };
    assert_eq!(
        scan(Cursor::new(b"a,b,c\n"), Format::Csv, limits, d()),
        Err(ScanError::ColumnLimit)
    );
    assert_eq!(
        scan(
            Cursor::new(br#"{"a":1,"b":2,"c":3}"#),
            Format::Jsonl,
            limits,
            d()
        ),
        Err(ScanError::ColumnLimit)
    );
}
#[test]
fn chunk_boundaries_independent() {
    let b = "\u{feff}\"email\",note\r\n\"用户@例子.test\",\"x\n\"\"y\"\"\"\r\n".as_bytes();
    let baseline = run(b, Format::Csv).unwrap();
    for size in [1, 2, 3, 5, 7, 13, 64] {
        assert_eq!(
            scan(
                BufReader::with_capacity(size, Cursor::new(b)),
                Format::Csv,
                Limits::default(),
                d()
            )
            .unwrap(),
            baseline
        );
    }
}
#[test]
fn jsonl_chunk_boundaries() {
    let b = b"{\"x\":\"a@example.test\"}\r\n{\"x\":123}";
    let r = run(b, Format::Jsonl).unwrap();
    for size in [1, 2, 3, 11] {
        assert_eq!(
            scan(
                BufReader::with_capacity(size, Cursor::new(b)),
                Format::Jsonl,
                Limits::default(),
                d()
            )
            .unwrap(),
            r
        )
    }
}
#[test]
fn read_failure_no_partial_report() {
    struct Broken {
        read: bool,
    }
    impl Read for Broken {
        fn read(&mut self, b: &mut [u8]) -> std::io::Result<usize> {
            if self.read {
                return Err(std::io::Error::other("CANARY_ERROR"));
            }
            self.read = true;
            b[..4].copy_from_slice(b"a\nx\n");
            Ok(4)
        }
    }
    assert_eq!(
        scan(
            BufReader::new(Broken { read: false }),
            Format::Csv,
            Limits::default(),
            d()
        ),
        Err(ScanError::Io)
    )
}
#[test]
fn empty_input_and_invalid_limits() {
    assert_eq!(run(b"", Format::Csv), Err(ScanError::EmptyCsv));
    assert_eq!(run(b"", Format::Jsonl).unwrap().rows, 0);
    assert_eq!(
        scan(
            Cursor::new(b"x"),
            Format::Text,
            Limits {
                cell_bytes: 0,
                ..Limits::default()
            },
            d()
        ),
        Err(ScanError::InvalidLimits)
    )
}
#[test]
fn long_header_is_rejected_without_output() {
    let b = format!("{}\n", "x".repeat(257));
    assert_eq!(run(b.as_bytes(), Format::Csv), Err(ScanError::HeaderLimit));
}
#[test]
fn synthetic_generated_csv_mutations_never_panic() {
    // Exhaustive 5-byte corpus over framing characters (7^5 cases).
    let alphabet = [b'a', b',', b'"', b'\r', b'\n', b' ', 0xff];
    for i in 0..7u32.pow(5) {
        let mut n = i;
        let mut bytes = b"a,b\n".to_vec();
        for _ in 0..5 {
            bytes.push(alphabet[(n % 7) as usize]);
            n /= 7;
        }
        let _ = run(&bytes, Format::Csv);
    }
}
