use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const SCHEMA_VERSION: u32 = 1;
pub const ENGINE_VERSION: &str = env!("CARGO_PKG_VERSION");
pub const MAX_TABLES: usize = 128;
pub const MAX_COLUMNS: usize = 4096;
pub const MAX_RELATIONS: usize = 4096;
pub const MAX_KEY_COLUMNS: usize = 64;

/// Metadata only. Identifiers must be ASCII, 1–64 bytes; no raw data values.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Contract {
    pub schema_version: u32,
    pub dataset_id: String,
    pub tables: BTreeMap<String, Table>,
    pub relations: BTreeMap<String, ForeignKey>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Table {
    pub columns: BTreeMap<String, Column>,
    pub primary_key: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Column {
    pub data_type: DataType,
    pub nullable: bool,
    pub sensitivity: Sensitivity,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DataType {
    Text,
    Integer,
    Boolean,
    Date,
    Decimal,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Sensitivity {
    Public,
    DirectIdentifier,
    QuasiIdentifier,
    Secret,
    Unknown,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ForeignKey {
    pub from_table: String,
    pub from_columns: Vec<String>,
    pub to_table: String,
    pub to_columns: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Policy {
    pub schema_version: u32,
    pub policy_id: String,
    pub release_id: String,
    /// Exact validated contract fingerprint; reject drift.
    pub contract_digest: String,
    /// Explicit action for every field, keyed by table.column.
    pub rules: BTreeMap<String, Action>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Action {
    Keep {},
    Drop {},
    Redact {},
    Pseudonymize { namespace: String },
    Bucket { width: u64 },
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Diagnostic {
    pub code: String,
    pub location: String,
}
impl Diagnostic {
    pub(crate) fn new(code: &str, location: impl Into<String>) -> Self {
        Self {
            code: code.into(),
            location: location.into(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct KeyComponent {
    pub fields: Vec<String>,
    pub action: Action,
}

/// Private plan: schema names may themselves be sensitive. Not a release certificate.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Plan {
    pub schema_version: u32,
    pub engine_version: String,
    pub status: PlanStatus,
    pub dataset_id: String,
    pub policy_id: String,
    pub release_id: String,
    pub contract_digest: String,
    pub policy_digest: String,
    pub rules: BTreeMap<String, Action>,
    pub key_components: Vec<KeyComponent>,
    pub limitations: Vec<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PlanStatus {
    PlannedNotExecuted,
}
