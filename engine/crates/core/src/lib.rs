//! Pure, offline contract and policy planning. No record processing or security guarantee.
#![forbid(unsafe_code)]

mod model;
mod planner;
mod strict_json;

pub use model::*;
pub use planner::{compile, contract_fingerprint, validate_contract};
pub use strict_json::{parse_document, ParseError, MAX_DOCUMENT_BYTES};
