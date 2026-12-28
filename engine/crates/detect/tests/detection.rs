use std::sync::OnceLock;
use zeroleak_detect::{hint, DetectError, Detector, Evidence, Kind, IBAN_PROFILES, MAX_CELL_BYTES};
fn d() -> &'static Detector {
    static D: OnceLock<Detector> = OnceLock::new();
    D.get_or_init(Detector::new)
}
fn evidence(s: &str, h: Option<Kind>, k: Kind) -> Option<Evidence> {
    d().scan(s, h).unwrap().0.get(&k).copied()
}
// Generated purely for syntax tests; no real records or issuance assertions.
fn luhn_digit(base: &str) -> String {
    let mut sum = 0u32;
    for (i, c) in base.bytes().rev().enumerate() {
        let n = (c - b'0') as u32;
        sum += if i % 2 == 0 {
            if n >= 5 {
                2 * n - 9
            } else {
                2 * n
            }
        } else {
            n
        };
    }
    format!("{base}{}", (10 - sum % 10) % 10)
}
fn cpf(base: &str) -> String {
    let mut s = base.to_owned();
    for n in [9, 10] {
        let sum: u32 = s
            .bytes()
            .enumerate()
            .map(|(i, b)| ((b - b'0') as u32) * ((n + 1 - i) as u32))
            .sum();
        s.push(char::from(
            b'0' + (if sum % 11 < 2 { 0 } else { 11 - sum % 11 }) as u8,
        ));
    }
    s
}
fn cnpj(base: &str) -> String {
    let mut s = base.to_owned();
    for _ in 0..2 {
        let mut weight = 2;
        let mut sum = 0u32;
        for b in s.bytes().rev() {
            sum += (b - 48) as u32 * weight;
            weight = if weight == 9 { 2 } else { weight + 1 };
        }
        let r = sum % 11;
        s.push(char::from(b'0' + (if r < 2 { 0 } else { 11 - r }) as u8));
    }
    s
}
fn tr(base: &str) -> String {
    let a: Vec<_> = base.bytes().map(|b| (b - b'0') as i32).collect();
    let x = (7 * (a[0] + a[2] + a[4] + a[6] + a[8]) - a[1] - a[3] - a[5] - a[7]).rem_euclid(10);
    format!("{base}{x}{}", (a.iter().sum::<i32>() + x) % 10)
}
fn cn(base: &str) -> String {
    let weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2];
    let r: usize = base
        .bytes()
        .zip(weights)
        .map(|(b, w)| ((b - 48) as usize) * w)
        .sum::<usize>()
        % 11;
    format!("{base}{}", b"10X98765432"[r] as char)
}
fn iban(country: &str, shape: &str) -> String {
    let bban: String = shape
        .chars()
        .map(|c| if c == 'a' { 'Z' } else { '0' })
        .collect();
    let s = format!("{bban}{country}00");
    let num: String = s
        .chars()
        .map(|c| {
            if c.is_ascii_digit() {
                c.to_string()
            } else {
                ((c as u8 - b'A' + 10) as u32).to_string()
            }
        })
        .collect();
    let mut rem = 0u32;
    for b in num.bytes() {
        rem = (10 * rem + (b - 48) as u32) % 97
    }
    format!("{country}{:02}{bban}", 98 - rem)
}
fn mutate(s: &str) -> String {
    let mut s = s.to_owned();
    let c = s.pop().unwrap();
    s.push(if c == '9' { '0' } else { '9' });
    s
}
#[test]
fn all_iban_profiles_validate_and_mutation_rejected() {
    for &(cc, shape) in IBAN_PROFILES {
        let v = iban(cc, shape);
        assert_eq!(
            evidence(&v, None, Kind::Iban),
            Some(Evidence::Checksum),
            "{cc}"
        );
        assert_ne!(
            evidence(&mutate(&v), Some(Kind::Iban), Kind::Iban),
            Some(Evidence::Checksum),
            "{cc}"
        );
        assert_eq!(
            evidence(&format!("wire {v} next"), None, Kind::Iban),
            Some(Evidence::Checksum),
            "{cc}"
        );
        let grouped = v
            .as_bytes()
            .chunks(4)
            .map(|b| std::str::from_utf8(b).unwrap())
            .collect::<Vec<_>>()
            .join(" ");
        assert_eq!(
            evidence(&grouped, None, Kind::Iban),
            Some(Evidence::Checksum),
            "{cc}"
        );
    }
}
#[test]
fn iban_unknown_country_not_valid() {
    assert_ne!(
        evidence("ZZ001234567890123456", Some(Kind::Iban), Kind::Iban),
        Some(Evidence::Checksum)
    );
}
#[test]
fn iban_unicode_prefix_never_panics() {
    let _ = d().scan("KA12AA ſA1234", None).unwrap();
}
#[test]
fn brazil_cpf_checksum_and_mutation() {
    let v = cpf("987654320");
    assert_eq!(
        evidence(&v, Some(Kind::BrCpf), Kind::BrCpf),
        Some(Evidence::Checksum)
    );
    assert_eq!(
        evidence(&mutate(&v), Some(Kind::BrCpf), Kind::BrCpf),
        Some(Evidence::Context)
    );
}
#[test]
fn cpf_repeated_digits_context_only() {
    assert_eq!(
        evidence("00000000000", Some(Kind::BrCpf), Kind::BrCpf),
        Some(Evidence::Context)
    )
}
#[test]
fn brazil_cnpj_numeric_and_alphanumeric() {
    for base in ["000000000001", "ZZZZZZZZ0001"] {
        let v = cnpj(base);
        assert_eq!(
            evidence(&v, Some(Kind::BrCnpj), Kind::BrCnpj),
            Some(Evidence::Checksum)
        );
        assert_eq!(
            evidence(&mutate(&v), Some(Kind::BrCnpj), Kind::BrCnpj),
            Some(Evidence::Context)
        );
    }
}
#[test]
fn turkey_checksum_and_mutation() {
    let v = tr("123456789");
    assert_eq!(
        evidence(&v, Some(Kind::TrId), Kind::TrId),
        Some(Evidence::Checksum)
    );
    assert_eq!(
        evidence(&mutate(&v), Some(Kind::TrId), Kind::TrId),
        Some(Evidence::Context)
    );
}
#[test]
fn south_africa_valid_date_and_checksum() {
    let v = luhn_digit("000229000008");
    assert_eq!(
        evidence(&v, Some(Kind::ZaId), Kind::ZaId),
        Some(Evidence::Checksum)
    );
    let invalid = luhn_digit("010229000008");
    assert_eq!(
        evidence(&invalid, Some(Kind::ZaId), Kind::ZaId),
        Some(Evidence::Context)
    );
}
#[test]
fn china_shape_and_checksum_with_synthetic_region() {
    let v = cn("99999920000229001");
    assert_eq!(
        evidence(&v, Some(Kind::CnId), Kind::CnId),
        Some(Evidence::Checksum)
    );
    let invalid = cn("99999920010229001");
    assert_eq!(
        evidence(&invalid, Some(Kind::CnId), Kind::CnId),
        Some(Evidence::Context)
    );
    assert_eq!(
        evidence(&mutate(&v), Some(Kind::CnId), Kind::CnId),
        Some(Evidence::Context)
    );
}
#[test]
fn us_ssn_reserved_area_and_group() {
    assert_eq!(
        evidence("123-45-6789", None, Kind::UsSsn),
        Some(Evidence::Format)
    );
    for s in [
        "000-45-6789",
        "666-45-6789",
        "900-45-6789",
        "123-00-6789",
        "123-45-0000",
    ] {
        assert_eq!(
            evidence(s, Some(Kind::UsSsn), Kind::UsSsn),
            Some(Evidence::Context)
        );
    }
}
#[test]
fn uk_nino_shape_and_restricted_prefix() {
    assert_eq!(
        evidence("AB 12 34 56 C", Some(Kind::UkNino), Kind::UkNino),
        Some(Evidence::Format)
    );
    assert_eq!(
        evidence("QQ 12 34 56 C", Some(Kind::UkNino), Kind::UkNino),
        Some(Evidence::Context)
    );
}
#[test]
fn india_pan_shape_only() {
    assert_eq!(
        evidence("ZZZPZ1234Z", Some(Kind::InPan), Kind::InPan),
        Some(Evidence::Format)
    );
    assert_eq!(
        evidence("ZZZPZ123ZZ", Some(Kind::InPan), Kind::InPan),
        Some(Evidence::Context)
    );
}
#[test]
fn national_digits_unlabeled_not_assumed() {
    let v = tr("123456789");
    assert_eq!(evidence(&v, None, Kind::TrId), None);
}
#[test]
fn unicode_fullwidth_and_arabic_indic() {
    let v = tr("123456789");
    for zero in [0xff10, 0x0660, 0x06f0, 0x0966] {
        let localized: String = v
            .bytes()
            .map(|b| char::from_u32(zero + (b - b'0') as u32).unwrap())
            .collect();
        assert_eq!(
            evidence(&localized, Some(Kind::TrId), Kind::TrId),
            Some(Evidence::Checksum)
        );
    }
}
#[test]
fn control_obfuscation_detected() {
    let s = "x\u{200b}@example.test";
    let r = d().scan(s, None).unwrap().0;
    assert_eq!(r[&Kind::UnicodeObfuscation], Evidence::Pattern);
    assert_eq!(r[&Kind::Email], Evidence::Pattern);
}
#[test]
fn unicode_email_heuristic() {
    assert_eq!(
        evidence("用户@例子.test", None, Kind::Email),
        Some(Evidence::Pattern)
    );
}
#[test]
fn malformed_email_no_pattern() {
    assert_eq!(evidence("a..b@example.test", None, Kind::Email), None);
    assert_eq!(evidence("a@localhost", None, Kind::Email), None);
}
#[test]
fn payment_syntax_and_long_run_rejected() {
    let v = luhn_digit("411111111111111");
    assert_eq!(
        evidence(&v, None, Kind::PaymentCard),
        Some(Evidence::Checksum)
    );
    assert_eq!(evidence(&mutate(&v), None, Kind::PaymentCard), None);
    assert_eq!(
        evidence(&format!("{v} 1234"), None, Kind::PaymentCard),
        None
    );
}
#[test]
fn ip_range_is_checked() {
    assert_eq!(
        evidence("192.0.2.12", None, Kind::Ipv4),
        Some(Evidence::Format)
    );
    assert_eq!(evidence("999.0.2.12", None, Kind::Ipv4), None);
}
#[test]
fn generic_secrets_and_context() {
    assert_eq!(
        evidence(
            "api_key=SYNTHETIC_NOT_A_REAL_SECRET",
            None,
            Kind::SecretMarker
        ),
        Some(Evidence::Pattern)
    );
    assert_eq!(
        evidence("not-real", Some(Kind::SecretMarker), Kind::SecretMarker),
        Some(Evidence::Context)
    );
}
#[test]
fn formula_candidate_not_execution() {
    assert_eq!(
        evidence("  =SUM(A1:A2)", None, Kind::SpreadsheetFormula),
        Some(Evidence::Pattern)
    );
    assert_eq!(
        evidence("\t@item", None, Kind::SpreadsheetFormula),
        Some(Evidence::Pattern)
    );
}
#[test]
fn bounded_cell_and_unicode_expansion() {
    assert_eq!(
        d().scan(&"x".repeat(MAX_CELL_BYTES + 1), None),
        Err(DetectError::CellTooLarge)
    );
    let s = "\u{fdfa}".repeat(MAX_CELL_BYTES / 3);
    assert_eq!(d().scan(&s, None), Err(DetectError::NormalizedTooLarge));
}
#[test]
fn aliases_are_localized() {
    assert_eq!(hint("身份证号"), Some(Kind::CnId));
    assert_eq!(hint("E-mail"), Some(Kind::Email));
    assert_eq!(hint("ＴＣＫＮ"), Some(Kind::TrId));
    assert_eq!(hint("transaction_id"), None);
}
#[test]
fn empty_sensitive_field_no_candidate() {
    assert!(d().scan(" ", Some(Kind::TrId)).unwrap().0.is_empty());
}
