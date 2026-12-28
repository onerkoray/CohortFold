use std::{path::PathBuf, process::Command};

fn example(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../examples")
        .join(name)
}
#[test]
fn plan_runs() {
    let output = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("plan")
        .arg(example("contract.json"))
        .arg(example("policy.json"))
        .output()
        .unwrap();
    assert!(output.status.success(), "{:?}", output.stderr);
    let result: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(result["status"], "planned_not_executed");
    assert!(output.stderr.is_empty());
}
#[test]
fn validate_runs() {
    let output = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("validate")
        .arg(example("contract.json"))
        .output()
        .unwrap();
    assert!(output.status.success());
    let result: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(result["records_checked"], false);
}
#[test]
fn missing_file_path_not_disclosed() {
    let output = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .args(["validate", "CANARY_PRIVATE_PATH_DOES_NOT_EXIST"])
        .output()
        .unwrap();
    assert_eq!(output.status.code(), Some(2));
    assert!(!String::from_utf8_lossy(&output.stderr).contains("CANARY_PRIVATE"));
    assert!(output.stdout.is_empty());
}
#[test]
fn invalid_args_do_not_echo() {
    let output = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("CANARY_PRIVATE_ARG")
        .output()
        .unwrap();
    assert_eq!(output.status.code(), Some(2));
    assert!(!String::from_utf8_lossy(&output.stderr).contains("CANARY_PRIVATE"));
}

fn temp_document(contents: &[u8], name: &str) -> PathBuf {
    let path =
        std::env::temp_dir().join(format!("zeroleak-test-{}-{name}.json", std::process::id()));
    use std::io::Write;
    std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .unwrap()
        .write_all(contents)
        .unwrap();
    path
}
#[test]
fn invalid_json_no_output_or_raw_value() {
    let path = temp_document(b"{\"bad\":\"CANARY_PRIVATE_VALUE\"", "bad");
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("validate")
        .arg(&path)
        .output()
        .unwrap();
    std::fs::remove_file(path).unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(out.stdout.is_empty());
    assert!(!String::from_utf8_lossy(&out.stderr).contains("CANARY_PRIVATE_VALUE"));
}
#[test]
fn duplicate_key_policy_no_success() {
    let path = temp_document(br#"{"schema_version":1,"schema_version":2}"#, "duplicate");
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("plan")
        .arg(example("contract.json"))
        .arg(&path)
        .output()
        .unwrap();
    std::fs::remove_file(path).unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(out.stdout.is_empty());
}
#[test]
fn rejection_does_not_emit_plan() {
    let mut policy: serde_json::Value =
        serde_json::from_slice(&std::fs::read(example("policy.json")).unwrap()).unwrap();
    policy["rules"]
        .as_object_mut()
        .unwrap()
        .remove("customers.email");
    let path = temp_document(&serde_json::to_vec(&policy).unwrap(), "missing");
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("plan")
        .arg(example("contract.json"))
        .arg(&path)
        .output()
        .unwrap();
    std::fs::remove_file(path).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
    let err: serde_json::Value = serde_json::from_slice(&out.stderr).unwrap();
    assert_eq!(err["status"], "rejected");
    assert_eq!(err["diagnostics"][0]["code"], "missing_policy_rule");
}
#[test]
fn directory_rejected() {
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("validate")
        .arg(example("contract.json").parent().unwrap())
        .output()
        .unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(out.stdout.is_empty());
}

#[test]
fn scan_csv_no_canary_leak() {
    let path = temp_document(
        b"email,api_key\nCANARY@example.test,PRIVATE_CANARY_SECRET\n",
        "scan",
    );
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("scan")
        .arg("csv")
        .arg(&path)
        .output()
        .unwrap();
    std::fs::remove_file(path).unwrap();
    assert!(out.status.success());
    assert!(!String::from_utf8_lossy(&out.stdout).contains("CANARY"));
    assert!(out.stderr.is_empty());
    let value: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
    assert_eq!(value["rows"], 1);
    assert_eq!(value["candidates"]["email"]["pattern"], 1);
}
#[test]
fn scan_rejected_late_row_no_partial_output() {
    let path = temp_document(b"a,b\nx,y\nCANARY\n", "scan_bad");
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("scan")
        .arg("csv")
        .arg(&path)
        .output()
        .unwrap();
    std::fs::remove_file(path).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
    assert!(!String::from_utf8_lossy(&out.stderr).contains("CANARY"));
}
#[test]
fn scan_row_limit_rejected() {
    let path = temp_document(b"a\nx\ny\n", "scan_limit");
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .arg("scan")
        .arg("csv")
        .arg(&path)
        .args(["--max-rows", "1"])
        .output()
        .unwrap();
    std::fs::remove_file(path).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
}
#[test]
fn scan_duplicate_options_rejected() {
    let out = Command::new(env!("CARGO_BIN_EXE_zeroleak"))
        .args([
            "scan",
            "csv",
            "CANARY",
            "--max-rows",
            "1",
            "--max-rows",
            "2",
        ])
        .output()
        .unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(out.stdout.is_empty());
    assert!(!String::from_utf8_lossy(&out.stderr).contains("CANARY"));
}
