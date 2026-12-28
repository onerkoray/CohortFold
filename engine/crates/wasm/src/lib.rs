//! Portable v1. The only ABI boundary is linear-memory ownership; no unsafe blocks,
//! host functions, network, file-system calls or non-deterministic inputs.
use serde_json::{json, Value};
use std::{cell::RefCell, io::Cursor};
use zeroleak_core::{compile, contract_fingerprint, parse_document, Contract, Policy};
use zeroleak_ingest::{scan, Format, Limits};

const CAP: usize = 8 * 1024 * 1024;
const ROWS: u64 = 250_000;
const OUTPUT: usize = 8 * 1024 * 1024;

fn error(code: &str) -> Value {
    json!({"status":"error","code":code})
}

fn operation(mode: u32, input: &[u8], policy: &[u8]) -> Value {
    if input.len() > CAP || policy.len() > CAP {
        return error("input_byte_limit");
    }
    if mode == 1 || mode == 2 {
        let c: Contract = match parse_document(input) {
            Ok(v) => v,
            Err(e) => return error(&e.to_string()),
        };
        if mode == 1 {
            return match contract_fingerprint(&c) {
                Ok(digest) => {
                    json!({"status":"metadata_valid","records_checked":false,"contract_digest":digest})
                }
                Err(e) => json!({"status":"rejected","diagnostics":e}),
            };
        }
        let p: Policy = match parse_document(policy) {
            Ok(v) => v,
            Err(e) => return error(&e.to_string()),
        };
        return match compile(&c, &p) {
            Ok(plan) => {
                serde_json::to_value(plan).unwrap_or_else(|_| error("serialization_failure"))
            }
            Err(e) => json!({"status":"rejected","diagnostics":e}),
        };
    }
    let format = match mode {
        3 => Format::Csv,
        4 => Format::Tsv,
        5 => Format::Semicolon,
        6 => Format::Jsonl,
        7 => Format::Text,
        _ => return error("invalid_operation"),
    };
    let limits = Limits {
        input_bytes: CAP as u64,
        rows: ROWS,
        ..Limits::default()
    };
    match scan(
        Cursor::new(input),
        format,
        limits,
        &zeroleak_detect::Detector::new(),
    ) {
        Ok(report) => {
            serde_json::to_value(report).unwrap_or_else(|_| error("serialization_failure"))
        }
        Err(e) => error(e.code()),
    }
}

// Input slots hold initialized bytes. The host writes only within a reserved
// slot and never calls Rust while a write is in progress. No pointer is read
// by Rust via raw dereference; Vec owns all allocations. One job per instance.
#[derive(Default)]
struct State {
    slots: [Option<Vec<u8>>; 2],
    output: Vec<u8>,
    consumed: bool,
}
thread_local! {
    static STATE: RefCell<State> = RefCell::new(State::default());
}

#[cfg_attr(target_arch = "wasm32", unsafe(no_mangle))]
pub extern "C" fn zl_abi() -> u32 {
    1
}

#[cfg_attr(target_arch = "wasm32", unsafe(no_mangle))]
pub extern "C" fn zl_reserve(slot: u32, len: u32) -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        if s.consumed || slot > 1 || len as usize > CAP || s.slots[slot as usize].is_some() {
            return 0;
        }
        let mut v = vec![0; len as usize];
        let p = v.as_mut_ptr() as usize as u32;
        s.slots[slot as usize] = Some(v);
        p
    })
}

#[cfg_attr(target_arch = "wasm32", unsafe(no_mangle))]
pub extern "C" fn zl_run(mode: u32) -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        if s.consumed {
            return 0;
        }
        s.consumed = true;
        let input = s.slots[0].take();
        let policy = s.slots[1].take();
        let value = match (input, policy) {
            (Some(a), Some(b)) if mode == 2 => operation(mode, &a, &b),
            (Some(a), None) if mode != 2 => operation(mode, &a, &[]),
            _ => error("invalid_input_slots"),
        };
        let bytes = serde_json::to_vec(&value).unwrap_or_default();
        s.output = if bytes.is_empty() || bytes.len() > OUTPUT {
            br#"{"status":"error","code":"output_limit"}"#.to_vec()
        } else {
            bytes
        };
        s.output.len() as u32
    })
}

#[cfg_attr(target_arch = "wasm32", unsafe(no_mangle))]
pub extern "C" fn zl_result_ptr() -> u32 {
    STATE.with(|state| state.borrow().output.as_ptr() as usize as u32)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn defined_errors() {
        assert_eq!(operation(0, b"", b""), error("invalid_operation"));
        assert_eq!(operation(3, b"a,a\n1,2\n", b""), error("duplicate_header"));
        assert_eq!(operation(7, &[255], b""), error("invalid_utf8"));
    }

    #[test]
    fn validate_golden() {
        let c = include_bytes!("../../../examples/contract.json");
        let p = include_bytes!("../../../examples/policy.json");
        assert_eq!(operation(1, c, b"")["status"], "metadata_valid");
        let expected: Value =
            serde_json::from_slice(include_bytes!("../../../examples/expected-plan.json")).unwrap();
        assert_eq!(operation(2, c, p), expected);
    }
}
