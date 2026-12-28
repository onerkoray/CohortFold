use serde_json::Value;
use zeroleak_core::*;

fn fixture() -> (Contract, Policy) {
    (
        parse_document(include_bytes!("../../../examples/contract.json")).unwrap(),
        parse_document(include_bytes!("../../../examples/policy.json")).unwrap(),
    )
}
fn rejected(c: &Contract, p: &Policy, code: &str) {
    let errors = compile(c, p).unwrap_err();
    assert!(errors.iter().any(|e| e.code == code), "{errors:?}");
}
#[test]
fn sample_plan_explicit_and_private() {
    let (c, p) = fixture();
    let r = compile(&c, &p).unwrap();
    assert_eq!(r.status, PlanStatus::PlannedNotExecuted);
    assert_eq!(r.rules, p.rules);
    assert_eq!(r.key_components.len(), 2);
    assert_eq!(
        r.key_components[0].fields,
        ["customers.customer_id", "orders.customer_id"]
    );
    assert_eq!(r.contract_digest.len(), 71);
    assert_eq!(r.policy_digest.len(), 71);
}
#[test]
fn deterministic_plan() {
    let (c, p) = fixture();
    let a = compile(&c, &p).unwrap();
    for _ in 0..20 {
        assert_eq!(compile(&c, &p).unwrap(), a);
    }
    let p2: Policy = parse_document(&serde_json::to_vec_pretty(&p).unwrap()).unwrap();
    assert_eq!(compile(&c, &p2).unwrap(), a);
}
#[test]
fn digest_changes_with_release_and_contract() {
    let (mut c, mut p) = fixture();
    let a = compile(&c, &p).unwrap();
    p.release_id = "next_release".into();
    let b = compile(&c, &p).unwrap();
    assert_ne!(a.policy_digest, b.policy_digest);
    assert_eq!(a.contract_digest, b.contract_digest);
    c.tables
        .get_mut("customers")
        .unwrap()
        .columns
        .get_mut("age")
        .unwrap()
        .nullable = false;
    p.contract_digest = contract_fingerprint(&c).unwrap();
    let d = compile(&c, &p).unwrap();
    assert_ne!(a.contract_digest, d.contract_digest);
}
#[test]
fn missing_rule_fails_closed() {
    let (c, mut p) = fixture();
    p.rules.remove("customers.email");
    rejected(&c, &p, "missing_policy_rule");
}
#[test]
fn unknown_rule_rejected() {
    let (c, mut p) = fixture();
    p.rules.insert("orders.unseen".into(), Action::Keep {});
    rejected(&c, &p, "unknown_policy_field");
}
#[test]
fn secret_must_drop() {
    let (c, mut p) = fixture();
    p.rules.insert("customers.token".into(), Action::Redact {});
    rejected(&c, &p, "restricted_field_must_drop");
}
#[test]
fn unknown_classification_must_drop() {
    let (mut c, p) = fixture();
    c.tables
        .get_mut("orders")
        .unwrap()
        .columns
        .get_mut("total_cents")
        .unwrap()
        .sensitivity = Sensitivity::Unknown;
    rejected(&c, &p, "restricted_field_must_drop");
}
#[test]
fn sensitive_keep_rejected() {
    let (c, mut p) = fixture();
    p.rules.insert("customers.email".into(), Action::Keep {});
    rejected(&c, &p, "sensitive_field_cannot_keep");
}
#[test]
fn key_mismatch_rejected() {
    let (c, mut p) = fixture();
    p.rules.insert(
        "orders.customer_id".into(),
        Action::Pseudonymize {
            namespace: "other".into(),
        },
    );
    rejected(&c, &p, "inconsistent_key_component_action");
}
#[test]
fn key_drop_rejected() {
    let (c, mut p) = fixture();
    for key in ["customers.customer_id", "orders.customer_id"] {
        p.rules.insert(key.into(), Action::Drop {});
    }
    rejected(&c, &p, "key_action_not_preserving");
}
#[test]
fn reused_namespace_rejected() {
    let (c, mut p) = fixture();
    p.rules.insert(
        "customers.email".into(),
        Action::Pseudonymize {
            namespace: "customer".into(),
        },
    );
    rejected(&c, &p, "undeclared_namespace_reuse");
}
#[test]
fn malformed_key_version_rejected() {
    let (mut c, p) = fixture();
    c.schema_version = 2;
    rejected(&c, &p, "unsupported_schema_version");
}
#[test]
fn malformed_policy_version_rejected() {
    let (c, mut p) = fixture();
    p.schema_version = 3;
    rejected(&c, &p, "unsupported_schema_version");
}
#[test]
fn nullable_primary_key_rejected() {
    let (mut c, p) = fixture();
    c.tables
        .get_mut("orders")
        .unwrap()
        .columns
        .get_mut("order_id")
        .unwrap()
        .nullable = true;
    rejected(&c, &p, "nullable_primary_key");
}
#[test]
fn relation_wrong_type_rejected() {
    let (mut c, p) = fixture();
    c.tables
        .get_mut("orders")
        .unwrap()
        .columns
        .get_mut("customer_id")
        .unwrap()
        .data_type = DataType::Integer;
    rejected(&c, &p, "relation_type_mismatch");
}
#[test]
fn relation_wrong_target_rejected() {
    let (mut c, p) = fixture();
    c.relations.get_mut("order_customer").unwrap().to_columns = vec!["email".into()];
    rejected(&c, &p, "relation_target_not_primary_key");
}
#[test]
fn missing_relation_table_rejected() {
    let (mut c, p) = fixture();
    c.relations.get_mut("order_customer").unwrap().to_table = "missing".into();
    rejected(&c, &p, "missing_relation_table");
}
#[test]
fn repeated_relation_column_rejected() {
    let (mut c, p) = fixture();
    let r = c.relations.get_mut("order_customer").unwrap();
    r.from_columns.push("customer_id".into());
    r.to_columns.push("customer_id".into());
    rejected(&c, &p, "invalid_relation_arity");
}
#[test]
fn cycle_is_valid_and_stable() {
    let (mut c, mut p) = fixture();
    // Reverse relation uses the same declared key type and identifier; self-loop.
    c.relations.insert(
        "self_link".into(),
        ForeignKey {
            from_table: "customers".into(),
            from_columns: vec!["customer_id".into()],
            to_table: "customers".into(),
            to_columns: vec!["customer_id".into()],
        },
    );
    p.contract_digest = contract_fingerprint(&c).unwrap();
    assert_eq!(compile(&c, &p).unwrap().key_components.len(), 2);
}
#[test]
fn invalid_identifier_not_echoed() {
    let (mut c, p) = fixture();
    c.dataset_id = "invalid secret!".into();
    let r = compile(&c, &p).unwrap_err();
    assert!(!serde_json::to_string(&r)
        .unwrap()
        .contains("invalid secret!"));
}
#[test]
fn zero_bucket_rejected() {
    let (c, mut p) = fixture();
    p.rules
        .insert("customers.age".into(), Action::Bucket { width: 0 });
    rejected(&c, &p, "invalid_integer_bucket");
}
#[test]
fn wrong_type_rejected() {
    let (c, mut p) = fixture();
    p.rules
        .insert("orders.total_cents".into(), Action::Redact {});
    rejected(&c, &p, "action_requires_text");
}
#[test]
fn duplicate_nested_keys_rejected() {
    assert_eq!(
        parse_document::<Value>(br#"{"x":{"kind":"drop","kind":"keep"}}"#),
        Err(ParseError::InvalidJson)
    );
    assert_eq!(
        parse_document::<Value>(br#"{"x":1,"\u0078":2}"#),
        Err(ParseError::InvalidJson)
    );
}
#[test]
fn unknown_member_rejected() {
    let (c, _) = fixture();
    let mut v = serde_json::to_value(c).unwrap();
    v["tables"]["customers"]["columns"]["age"]["extra"] = true.into();
    assert_eq!(
        parse_document::<Contract>(&serde_json::to_vec(&v).unwrap()),
        Err(ParseError::InvalidShape)
    );
}
#[test]
fn unknown_action_member_rejected() {
    assert_eq!(
        parse_document::<Action>(br#"{"kind":"keep","extra":true}"#),
        Err(ParseError::InvalidShape)
    );
}
#[test]
fn too_large_rejected() {
    assert_eq!(
        parse_document::<Value>(&vec![b' '; MAX_DOCUMENT_BYTES + 1]),
        Err(ParseError::TooLarge)
    );
}
#[test]
fn malformed_rejected() {
    assert!(parse_document::<Value>(b"{").is_err());
    assert!(parse_document::<Value>(b"{} {}").is_err());
    let deep = format!("{}0{}", "[".repeat(200), "]".repeat(200));
    assert!(parse_document::<Value>(deep.as_bytes()).is_err());
}
#[test]
fn contract_table_cap() {
    let (mut c, p) = fixture();
    let t = c.tables["orders"].clone();
    for i in 0..MAX_TABLES {
        c.tables.insert(format!("table_{i}"), t.clone());
    }
    rejected(&c, &p, "contract_size_limit");
}
#[test]
fn deterministic_property_plans_across_permuted_rule_objects() {
    let (c, p) = fixture();
    let canonical = compile(&c, &p).unwrap();
    let entries: Vec<_> = p.rules.iter().collect();
    for offset in 0..entries.len() {
        let mut fields = Vec::new();
        for i in 0..entries.len() {
            let (k, v) = entries[(i + offset) % entries.len()];
            fields.push(format!(
                "{}:{}",
                serde_json::to_string(k).unwrap(),
                serde_json::to_string(v).unwrap()
            ));
        }
        let raw = format!(
            r#"{{"schema_version":1,"policy_id":"external_review_v1","release_id":"synthetic_release_a","contract_digest":"{}","rules":{{{}}}}}"#,
            p.contract_digest,
            fields.join(",")
        );
        let reordered = parse_document::<Policy>(raw.as_bytes()).unwrap();
        assert_eq!(compile(&c, &reordered).unwrap(), canonical);
    }
}

#[test]
fn stale_contract_binding_fails() {
    let (mut c, p) = fixture();
    c.tables
        .get_mut("customers")
        .unwrap()
        .columns
        .get_mut("email")
        .unwrap()
        .nullable = false;
    rejected(&c, &p, "contract_digest_mismatch");
}

#[test]
fn compound_key_order_is_significant() {
    let (mut c, mut p) = fixture();
    c.tables.get_mut("customers").unwrap().columns.insert(
        "region_id".into(),
        Column {
            data_type: DataType::Integer,
            nullable: false,
            sensitivity: Sensitivity::Public,
        },
    );
    c.tables.get_mut("orders").unwrap().columns.insert(
        "region_id".into(),
        Column {
            data_type: DataType::Integer,
            nullable: false,
            sensitivity: Sensitivity::Public,
        },
    );
    c.tables
        .get_mut("customers")
        .unwrap()
        .primary_key
        .push("region_id".into());
    let fk = c.relations.get_mut("order_customer").unwrap();
    fk.from_columns.push("region_id".into());
    fk.to_columns.push("region_id".into());
    p.rules
        .insert("customers.region_id".into(), Action::Keep {});
    p.rules.insert("orders.region_id".into(), Action::Keep {});
    p.contract_digest = contract_fingerprint(&c).unwrap();
    let plan = compile(&c, &p).unwrap();
    assert_eq!(plan.key_components.len(), 3);
    c.relations
        .get_mut("order_customer")
        .unwrap()
        .to_columns
        .reverse();
    rejected(&c, &p, "relation_target_not_primary_key");
}

#[test]
fn graph_connects_chained_relations() {
    let (mut c, mut p) = fixture();
    let sample = c.tables.get("customers").unwrap().columns["customer_id"].clone();
    for i in 0..32 {
        let name = format!("link_{i:02}");
        c.tables.insert(
            name.clone(),
            Table {
                columns: [("id".to_owned(), sample.clone())].into_iter().collect(),
                primary_key: vec!["id".into()],
            },
        );
        c.relations.insert(
            name.clone(),
            ForeignKey {
                from_table: name.clone(),
                from_columns: vec!["id".into()],
                to_table: if i == 0 {
                    "customers".into()
                } else {
                    format!("link_{:02}", i - 1)
                },
                to_columns: vec![if i == 0 {
                    "customer_id".into()
                } else {
                    "id".into()
                }],
            },
        );
        p.rules.insert(
            format!("{name}.id"),
            Action::Pseudonymize {
                namespace: "customer".into(),
            },
        );
    }
    // A real directed cycle is legal at metadata level.
    c.relations.insert(
        "back_link".into(),
        ForeignKey {
            from_table: "customers".into(),
            from_columns: vec!["customer_id".into()],
            to_table: "link_31".into(),
            to_columns: vec!["id".into()],
        },
    );
    p.contract_digest = contract_fingerprint(&c).unwrap();
    let plan = compile(&c, &p).unwrap();
    assert_eq!(plan.key_components[0].fields.len(), 34);
    assert_eq!(plan.key_components.len(), 2);
}

#[test]
fn sensitive_namespace_reuse_on_unrelated_keys_rejected() {
    let (mut c, mut p) = fixture();
    c.tables
        .get_mut("orders")
        .unwrap()
        .columns
        .get_mut("order_id")
        .unwrap()
        .data_type = DataType::Text;
    p.rules.insert(
        "orders.order_id".into(),
        Action::Pseudonymize {
            namespace: "customer".into(),
        },
    );
    p.contract_digest = contract_fingerprint(&c).unwrap();
    rejected(&c, &p, "namespace_reused_across_key_components");
}

#[test]
fn strict_action_variants_reject_unknown_parameters() {
    for raw in [
        br#"{"kind":"drop","x":1}"#.as_slice(),
        br#"{"kind":"redact","x":1}"#.as_slice(),
        br#"{"kind":"pseudonymize","namespace":"n","x":1}"#.as_slice(),
        br#"{"kind":"bucket","width":2,"x":1}"#.as_slice(),
    ] {
        assert_eq!(parse_document::<Action>(raw), Err(ParseError::InvalidShape));
    }
}
