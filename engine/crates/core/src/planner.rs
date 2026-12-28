use crate::model::*;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

fn valid_id(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 64
        && s.bytes()
            .next()
            .is_some_and(|b| b.is_ascii_alphabetic() || b == b'_')
        && s.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
}
fn field(table: &str, column: &str) -> String {
    format!("{table}.{column}")
}
fn check_id(errors: &mut Vec<Diagnostic>, id: &str, where_: &str) {
    // Invalid identifiers are never reflected into diagnostics.
    if !valid_id(id) {
        errors.push(Diagnostic::new("invalid_identifier", where_));
    }
}
fn unique(xs: &[String]) -> bool {
    xs.iter().collect::<BTreeSet<_>>().len() == xs.len()
}
fn finish(mut errors: Vec<Diagnostic>) -> Result<(), Vec<Diagnostic>> {
    errors.sort();
    errors.dedup();
    if errors.is_empty() {
        Ok(())
    } else {
        Err(errors)
    }
}
fn digest<T: Serialize>(v: &T, domain: &[u8]) -> Result<String, Vec<Diagnostic>> {
    let bytes = serde_json::to_vec(v)
        .map_err(|_| vec![Diagnostic::new("serialization_failure", "plan")])?;
    let mut h = Sha256::new();
    h.update(domain);
    h.update([0]);
    h.update(bytes);
    Ok(format!("sha256:{:x}", h.finalize()))
}

pub fn validate_contract(c: &Contract) -> Result<(), Vec<Diagnostic>> {
    let mut errors = Vec::new();
    if c.schema_version != SCHEMA_VERSION {
        errors.push(Diagnostic::new("unsupported_schema_version", "contract"));
    }
    check_id(&mut errors, &c.dataset_id, "dataset_id");
    if c.tables.is_empty()
        || c.tables.len() > MAX_TABLES
        || c.relations.len() > MAX_RELATIONS
        || c.tables.values().map(|t| t.columns.len()).sum::<usize>() > MAX_COLUMNS
    {
        errors.push(Diagnostic::new("contract_size_limit", "contract"));
        return finish(errors);
    }
    // Entire identifier domain validated before reflecting any table or column names.
    for (t, table) in &c.tables {
        check_id(&mut errors, t, "table");
        for col in table.columns.keys() {
            check_id(&mut errors, col, "column");
        }
        for col in &table.primary_key {
            check_id(&mut errors, col, "primary_key");
        }
    }
    for (r, fk) in &c.relations {
        check_id(&mut errors, r, "relation");
        check_id(&mut errors, &fk.from_table, "relation.from_table");
        check_id(&mut errors, &fk.to_table, "relation.to_table");
        for col in fk.from_columns.iter().chain(&fk.to_columns) {
            check_id(&mut errors, col, "relation.column");
        }
    }
    if !errors.is_empty() {
        return finish(errors);
    }
    for (t, table) in &c.tables {
        if table.columns.is_empty() {
            errors.push(Diagnostic::new("empty_table", t));
        }
        if table.primary_key.len() > MAX_KEY_COLUMNS || !unique(&table.primary_key) {
            errors.push(Diagnostic::new("invalid_primary_key", t));
        }
        for p in &table.primary_key {
            match table.columns.get(p) {
                None => errors.push(Diagnostic::new("missing_primary_key_column", field(t, p))),
                Some(col) if col.nullable => {
                    errors.push(Diagnostic::new("nullable_primary_key", field(t, p)))
                }
                _ => {}
            }
        }
    }
    for (r, fk) in &c.relations {
        let location = format!("relations.{r}");
        let (Some(from), Some(to)) = (c.tables.get(&fk.from_table), c.tables.get(&fk.to_table))
        else {
            errors.push(Diagnostic::new("missing_relation_table", location));
            continue;
        };
        if fk.from_columns.is_empty()
            || fk.from_columns.len() > MAX_KEY_COLUMNS
            || fk.from_columns.len() != fk.to_columns.len()
            || !unique(&fk.from_columns)
            || !unique(&fk.to_columns)
        {
            errors.push(Diagnostic::new("invalid_relation_arity", &location));
            continue;
        }
        if fk.to_columns != to.primary_key {
            errors.push(Diagnostic::new(
                "relation_target_not_primary_key",
                &location,
            ));
        }
        for (a, b) in fk.from_columns.iter().zip(&fk.to_columns) {
            match (from.columns.get(a), to.columns.get(b)) {
                (Some(x), Some(y)) if x.data_type != y.data_type => {
                    errors.push(Diagnostic::new("relation_type_mismatch", &location))
                }
                (Some(_), Some(_)) => {}
                _ => errors.push(Diagnostic::new("missing_relation_column", &location)),
            }
        }
    }
    finish(errors)
}

/// Hash typed, validated metadata, never record values.
pub fn contract_fingerprint(c: &Contract) -> Result<String, Vec<Diagnostic>> {
    validate_contract(c)?;
    digest(c, b"zeroleak-contract-v1")
}

/// Build deterministic equivalence classes for corresponding FK and PK positions.
fn components(c: &Contract) -> Vec<Vec<String>> {
    let mut graph: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for (table, t) in &c.tables {
        for col in &t.primary_key {
            graph.entry(field(table, col)).or_default();
        }
    }
    for fk in c.relations.values() {
        for (a, b) in fk.from_columns.iter().zip(&fk.to_columns) {
            let a = field(&fk.from_table, a);
            let b = field(&fk.to_table, b);
            graph.entry(a.clone()).or_default().insert(b.clone());
            graph.entry(b).or_default().insert(a);
        }
    }
    let mut seen = BTreeSet::new();
    let mut result = Vec::new();
    for root in graph.keys() {
        if seen.contains(root) {
            continue;
        }
        let mut stack = vec![root.clone()];
        let mut group = BTreeSet::new();
        while let Some(node) = stack.pop() {
            if !seen.insert(node.clone()) {
                continue;
            }
            group.insert(node.clone());
            if let Some(neighbors) = graph.get(&node) {
                stack.extend(neighbors.iter().cloned());
            }
        }
        result.push(group.into_iter().collect());
    }
    result
}

/// Compiles metadata to an explicit, fail-closed plan. Does not transform or certify records.
pub fn compile(c: &Contract, p: &Policy) -> Result<Plan, Vec<Diagnostic>> {
    let contract_digest = contract_fingerprint(c)?;
    let mut errors = Vec::new();
    if p.schema_version != SCHEMA_VERSION {
        errors.push(Diagnostic::new("unsupported_schema_version", "policy"));
    }
    check_id(&mut errors, &p.policy_id, "policy_id");
    check_id(&mut errors, &p.release_id, "release_id");
    if p.rules.len() > MAX_COLUMNS {
        return Err(vec![Diagnostic::new("policy_size_limit", "policy")]);
    }
    for (key, action) in &p.rules {
        let valid = key
            .split_once('.')
            .is_some_and(|(t, c)| valid_id(t) && valid_id(c));
        if !valid {
            errors.push(Diagnostic::new("invalid_field_reference", "policy.rules"));
        }
        if let Action::Pseudonymize { namespace } = action {
            check_id(&mut errors, namespace, "policy.namespace");
        }
    }
    finish(errors)?;
    let mut errors = Vec::new();
    if p.contract_digest != contract_digest {
        errors.push(Diagnostic::new(
            "contract_digest_mismatch",
            "policy.contract_digest",
        ));
    }
    let all: BTreeMap<_, _> = c
        .tables
        .iter()
        .flat_map(|(t, table)| table.columns.iter().map(move |(n, col)| (field(t, n), col)))
        .collect();
    for r in p.rules.keys() {
        if !all.contains_key(r) {
            errors.push(Diagnostic::new("unknown_policy_field", r));
        }
    }
    for (name, col) in &all {
        let Some(action) = p.rules.get(name) else {
            errors.push(Diagnostic::new("missing_policy_rule", name));
            continue;
        };
        match col.sensitivity {
            Sensitivity::Secret | Sensitivity::Unknown if action != &Action::Drop {} => {
                errors.push(Diagnostic::new("restricted_field_must_drop", name))
            }
            Sensitivity::DirectIdentifier | Sensitivity::QuasiIdentifier
                if action == &Action::Keep {} =>
            {
                errors.push(Diagnostic::new("sensitive_field_cannot_keep", name))
            }
            _ => {}
        }
        match action {
            Action::Pseudonymize { .. } | Action::Redact {} if col.data_type != DataType::Text => {
                errors.push(Diagnostic::new("action_requires_text", name))
            }
            Action::Bucket { width }
                if col.data_type != DataType::Integer || *width < 2 || *width > i64::MAX as u64 =>
            {
                errors.push(Diagnostic::new("invalid_integer_bucket", name))
            }
            Action::Bucket { .. } if col.sensitivity == Sensitivity::DirectIdentifier => {
                errors.push(Diagnostic::new("direct_identifier_cannot_bucket", name))
            }
            _ => {}
        }
    }
    let mut key_components = Vec::new();
    // Prevent using one namespace for unrelated key components: accidental cross-table linkage.
    let mut namespaces = BTreeSet::new();
    for group in components(c) {
        let Some(first) = group.first() else {
            continue;
        };
        let Some(action) = p.rules.get(first) else {
            continue;
        };
        if !matches!(action, Action::Keep {} | Action::Pseudonymize { .. }) {
            errors.push(Diagnostic::new("key_action_not_preserving", first));
        }
        if group.iter().any(|f| p.rules.get(f) != Some(action)) {
            errors.push(Diagnostic::new("inconsistent_key_component_action", first));
        }
        if let Action::Pseudonymize { namespace } = action {
            if !namespaces.insert(namespace.clone()) {
                errors.push(Diagnostic::new(
                    "namespace_reused_across_key_components",
                    first,
                ));
            }
        }
        key_components.push(KeyComponent {
            fields: group,
            action: action.clone(),
        });
    }
    // Any non-key field using a key namespace creates an undeclared linkage.
    let key_fields: BTreeSet<_> = key_components
        .iter()
        .flat_map(|g| g.fields.iter())
        .collect();
    for (name, action) in &p.rules {
        if let Action::Pseudonymize { namespace } = action {
            if !key_fields.contains(name) && !namespaces.insert(namespace.clone()) {
                errors.push(Diagnostic::new("undeclared_namespace_reuse", name));
            }
        }
    }
    finish(errors)?;
    Ok(Plan {
        schema_version: SCHEMA_VERSION,
        engine_version: ENGINE_VERSION.into(),
        status: PlanStatus::PlannedNotExecuted,
        dataset_id: c.dataset_id.clone(),
        policy_id: p.policy_id.clone(),
        release_id: p.release_id.clone(),
        contract_digest: digest(c,b"zeroleak-contract-v1")?,
        policy_digest: digest(p,b"zeroleak-policy-v1")?,
        rules: p.rules.clone(),
        key_components,
        limitations: vec![
            "Metadata only; declared types, classifications and relations have not been checked against records.".into(),
            "No data transformed, privacy risk measured, or release approved.".into(),
            "Pseudonymization namespaces are conceptual; no token generation or key storage exists.".into(),
            "This private plan contains field names; review before sharing.".into(),
        ],
    })
}
