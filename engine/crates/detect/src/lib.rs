//! Offline, bounded deterministic candidate detection. No raw matches are returned.
#![forbid(unsafe_code)]
mod validators;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::{borrow::Cow, collections::BTreeMap};
use unicode_normalization::UnicodeNormalization;
pub use validators::IBAN_PROFILES;

pub const PROFILE_VERSION: &str = "2026-12-26.1";
pub const MAX_CELL_BYTES: usize = 256 * 1024;
const MAX_NORMALIZED_BYTES: usize = MAX_CELL_BYTES * 4;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    Email,
    Iban,
    PaymentCard,
    Ipv4,
    SecretMarker,
    UsSsn,
    UkNino,
    BrCpf,
    BrCnpj,
    ZaId,
    InPan,
    CnId,
    TrId,
    UnicodeObfuscation,
    SpreadsheetFormula,
    SensitiveField,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Evidence {
    Context,
    Pattern,
    Format,
    Checksum,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DetectError {
    CellTooLarge,
    NormalizedTooLarge,
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Findings(pub BTreeMap<Kind, Evidence>);

pub fn hint(header: &str) -> Option<Kind> {
    // Bounded by ingestion before calling; metadata itself never emitted.
    if header.len() > 256 {
        return None;
    }
    let s: String = header.nfkc().flat_map(char::to_lowercase).collect();
    match s.trim().replace([' ', '-'], "_").as_str() {
        "ssn" | "us_ssn" | "social_security_number" => Some(Kind::UsSsn),
        "nino" | "uk_nino" | "national_insurance_number" => Some(Kind::UkNino),
        "cpf" | "br_cpf" => Some(Kind::BrCpf),
        "cnpj" | "br_cnpj" => Some(Kind::BrCnpj),
        "za_id" | "south_africa_id" | "south_african_id" => Some(Kind::ZaId),
        "in_pan" | "india_pan" | "pan_india" => Some(Kind::InPan),
        "cn_id" | "china_id" | "身份证" | "身份证号" | "公民身份号码" => {
            Some(Kind::CnId)
        }
        "tckn" | "tc_kimlik_no" | "tc_kimlik_numarası" | "tr_id" => Some(Kind::TrId),
        "email" | "email_address" | "e_mail" | "e_posta" => Some(Kind::Email),
        "card_number" | "payment_card" | "credit_card_number" => Some(Kind::PaymentCard),
        "iban" | "bank_iban" => Some(Kind::Iban),
        "password" | "passwd" | "secret" | "secret_key" | "api_key" | "access_token"
        | "private_key" | "authorization" => Some(Kind::SecretMarker),
        "full_name" | "first_name" | "last_name" | "address" | "postal_address" | "phone"
        | "phone_number" | "date_of_birth" | "birth_date" | "dob" | "姓名" | "地址"
        | "telefone" | "nome_completo" | "ad_soyad" | "doğum_tarihi" => Some(Kind::SensitiveField),
        _ => None,
    }
}
fn obfuscation(c: char) -> bool {
    matches!(c,'\u{200b}'..='\u{200f}'|'\u{202a}'..='\u{202e}'|'\u{2060}'..='\u{2069}'|'\u{feff}')
}
fn decimal_digit(c: char) -> char {
    let n = c as u32;
    for zero in [0x0660, 0x06f0, 0x0966, 0x09e6] {
        if (zero..zero + 10).contains(&n) {
            return char::from_u32(0x30 + n - zero).unwrap_or(c);
        }
    }
    c
}
fn normalized(s: &str) -> Result<(Cow<'_, str>, bool), DetectError> {
    if s.len() > MAX_CELL_BYTES {
        return Err(DetectError::CellTooLarge);
    }
    if s.is_ascii() {
        return Ok((Cow::Borrowed(s), false));
    }
    let mut result = String::with_capacity(s.len());
    let mut changed = false;
    for c in s.nfkc() {
        if obfuscation(c) {
            changed = true;
            continue;
        }
        let d = decimal_digit(c);
        if d != c {
            changed = true
        }
        if result.len() + d.len_utf8() > MAX_NORMALIZED_BYTES {
            return Err(DetectError::NormalizedTooLarge);
        }
        result.push(d);
    }
    Ok((Cow::Owned(result), changed || s.chars().any(obfuscation)))
}
fn record(m: &mut BTreeMap<Kind, Evidence>, k: Kind, e: Evidence) {
    m.entry(k).and_modify(|v| *v = (*v).max(e)).or_insert(e);
}
fn boundary(s: &str, start: usize, end: usize) -> bool {
    !s[..start]
        .chars()
        .next_back()
        .is_some_and(|c| c.is_alphanumeric() || c == '_')
        && !s[end..]
            .chars()
            .next()
            .is_some_and(|c| c.is_alphanumeric() || c == '_')
}
fn numeric_adjacent(s: &str, start: usize, end: usize) -> bool {
    let left = s[..start].chars().rev().find(|c| !matches!(c, ' ' | '-'));
    let right = s[end..].chars().find(|c| !matches!(c, ' ' | '-'));
    left.is_some_and(|c| c.is_ascii_digit()) || right.is_some_and(|c| c.is_ascii_digit())
}
fn compact(s: &str) -> String {
    s.chars()
        .filter(|c| !matches!(c, ' ' | '-' | '.'))
        .map(|c| c.to_ascii_uppercase())
        .collect()
}
fn compact_iban(s: &str) -> String {
    s.chars()
        .filter(|c| *c != ' ')
        .map(|c| c.to_ascii_uppercase())
        .collect()
}

fn email_shape(s: &str) -> bool {
    let Some((local, domain)) = s.split_once('@') else {
        return false;
    };
    !local.starts_with('.')
        && !local.ends_with('.')
        && !local.contains("..")
        && local.len() <= 64
        && domain.len() <= 253
        && domain.split('.').count() <= 7
        && domain.split('.').all(|label| {
            !label.is_empty()
                && label.len() <= 63
                && !label.starts_with('-')
                && !label.ends_with('-')
        })
}
fn iban_at(s: &str, start: usize, prefix_end: usize) -> bool {
    let code = s[start..start + 2].to_ascii_uppercase();
    let Some((_, shape)) = IBAN_PROFILES.iter().find(|(country, _)| *country == code) else {
        return false;
    };
    if s[..start]
        .chars()
        .next_back()
        .is_some_and(|c| c.is_alphanumeric() || c == '_')
    {
        return false;
    }
    let mut value = s[start..prefix_end].to_ascii_uppercase();
    let mut end = prefix_end;
    for (i, c) in s[prefix_end..].char_indices() {
        if value.len() == shape.len() + 4 {
            break;
        }
        if c == ' ' {
            if end != prefix_end && s.as_bytes()[end - 1] == b' ' {
                return false;
            }
        } else if c.is_ascii_alphanumeric() {
            value.push(c.to_ascii_uppercase());
        } else {
            return false;
        }
        end = prefix_end + i + c.len_utf8();
    }
    value.len() == shape.len() + 4 && boundary(s, start, end) && validators::iban(&value)
}

pub struct Detector {
    email: Regex,
    iban: Regex,
    card: Regex,
    ipv4: Regex,
    secret: Regex,
    ssn: Regex,
}
impl Detector {
    pub fn new() -> Self {
        // Bounded repetitions and Rust regex's non-backtracking implementation.
        Self{
            email:Regex::new(r"[\p{L}\p{N}._%+\-]+@[\p{L}\p{N}\-]+(?:\.[\p{L}\p{N}\-]+)+").expect("static pattern"),
            iban:Regex::new(r"[A-Za-z]{2}[0-9]{2}").expect("static pattern"),
            card:Regex::new(r"[0-9](?:[ -]?[0-9]){12,18}").expect("static pattern"),
            ipv4:Regex::new(r"[0-9]{1,3}(?:\.[0-9]{1,3}){3}").expect("static pattern"),
            secret:Regex::new(r"(?i)(?:-----begin (?:rsa |ec |openssh |encrypted )?private key-----|(?:api[_-]?key|access[_-]?token|password|secret)\s{0,8}[:=]\s{0,8}[^\s,;]{4,}|bearer\s{1,4}[a-z0-9._~+/-]{12,}|(?:ghp_|gho_|ghu_|ghs_|ghr_|github_pat_)[a-z0-9_]{16,})").expect("static pattern"),
            ssn:Regex::new(r"[0-9]{3}-[0-9]{2}-[0-9]{4}").expect("static pattern"),
        }
    }
    pub fn scan(&self, cell: &str, context: Option<Kind>) -> Result<Findings, DetectError> {
        let (norm, obfuscated) = normalized(cell)?;
        let mut r = BTreeMap::new();
        if obfuscated {
            record(&mut r, Kind::UnicodeObfuscation, Evidence::Pattern)
        }
        let s = norm.trim();
        if s.is_empty() {
            return Ok(Findings(r));
        }
        if s.starts_with(['=', '+', '-', '@']) || norm.starts_with(['\t', '\r', '\n']) {
            record(&mut r, Kind::SpreadsheetFormula, Evidence::Pattern);
        }
        if let Some(k) = context {
            // Nonempty declared sensitive column remains a candidate even if syntax/checksum is invalid.
            record(&mut r, k, Evidence::Context);
            if matches!(
                k,
                Kind::UsSsn
                    | Kind::UkNino
                    | Kind::BrCpf
                    | Kind::BrCnpj
                    | Kind::ZaId
                    | Kind::InPan
                    | Kind::CnId
                    | Kind::TrId
            ) {
                let c = compact(s);
                let (ok, e) = match k {
                    Kind::UsSsn => (validators::us_ssn(&c), Evidence::Format),
                    Kind::UkNino => (validators::uk_nino(&c), Evidence::Format),
                    Kind::BrCpf => (validators::cpf(&c), Evidence::Checksum),
                    Kind::BrCnpj => (validators::cnpj(&c), Evidence::Checksum),
                    Kind::ZaId => (validators::za_id(&c), Evidence::Checksum),
                    Kind::InPan => (validators::in_pan(&c), Evidence::Format),
                    Kind::CnId => (validators::cn_id(&c), Evidence::Checksum),
                    Kind::TrId => (validators::tr_id(&c), Evidence::Checksum),
                    _ => (false, Evidence::Context),
                };
                if ok {
                    record(&mut r, k, e)
                }
            }
            if k == Kind::Iban && validators::iban(&compact_iban(s)) {
                record(&mut r, k, Evidence::Checksum)
            }
            if k == Kind::PaymentCard {
                let c = compact(s);
                if (13..=19).contains(&c.len())
                    && c.bytes().all(|b| b.is_ascii_digit())
                    && !c.bytes().all(|b| b == c.as_bytes()[0])
                    && validators::luhn(&c)
                {
                    record(&mut r, k, Evidence::Checksum)
                }
            }
        }
        if s.contains('@') {
            for m in self.email.find_iter(s) {
                if boundary(s, m.start(), m.end()) && email_shape(m.as_str()) {
                    record(&mut r, Kind::Email, Evidence::Pattern);
                }
            }
        }
        if s.bytes().any(|b| b.is_ascii_digit()) {
            for m in self.iban.find_iter(s) {
                if iban_at(s, m.start(), m.end()) {
                    record(&mut r, Kind::Iban, Evidence::Checksum)
                }
            }
            for m in self.card.find_iter(s) {
                if !boundary(s, m.start(), m.end()) || numeric_adjacent(s, m.start(), m.end()) {
                    continue;
                }
                let c = compact(m.as_str());
                if !c.bytes().all(|b| b == c.as_bytes()[0]) && validators::luhn(&c) {
                    record(&mut r, Kind::PaymentCard, Evidence::Checksum)
                }
            }
            if s.contains('.') {
                for m in self.ipv4.find_iter(s) {
                    if boundary(s, m.start(), m.end())
                        && m.as_str().parse::<std::net::Ipv4Addr>().is_ok()
                    {
                        record(&mut r, Kind::Ipv4, Evidence::Format)
                    }
                }
            }
            if s.contains('-') {
                for m in self.ssn.find_iter(s) {
                    if boundary(s, m.start(), m.end()) && validators::us_ssn(&compact(m.as_str())) {
                        record(&mut r, Kind::UsSsn, Evidence::Format)
                    }
                }
            }
        }
        if s.contains([':', '=', '_', '-', ' ']) && self.secret.is_match(s) {
            record(&mut r, Kind::SecretMarker, Evidence::Pattern);
        }
        Ok(Findings(r))
    }
}
impl Default for Detector {
    fn default() -> Self {
        Self::new()
    }
}
