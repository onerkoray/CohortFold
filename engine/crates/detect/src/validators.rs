//! Format/checksum validators only: never query registries or assert issuance.
pub fn digits(s: &str) -> Option<Vec<u8>> {
    s.bytes()
        .map(|b| {
            if b.is_ascii_digit() {
                Some(b - b'0')
            } else {
                None
            }
        })
        .collect()
}
pub fn luhn(s: &str) -> bool {
    if s.is_empty() || !s.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    s.bytes()
        .rev()
        .enumerate()
        .map(|(i, b)| {
            let mut d = (b - b'0') as u32;
            if i % 2 == 1 {
                d *= 2;
                if d > 9 {
                    d -= 9;
                }
            }
            d
        })
        .sum::<u32>()
        % 10
        == 0
}
pub fn tr_id(s: &str) -> bool {
    let Some(d) = digits(s) else { return false };
    if d.len() != 11 || d[0] == 0 {
        return false;
    }
    let odds: i32 = [0, 2, 4, 6, 8].iter().map(|i| d[*i] as i32).sum();
    let evens: i32 = [1, 3, 5, 7].iter().map(|i| d[*i] as i32).sum();
    (7 * odds - evens).rem_euclid(10) == d[9] as i32
        && d[..10].iter().map(|v| *v as u32).sum::<u32>() % 10 == d[10] as u32
}
pub fn cpf(s: &str) -> bool {
    let Some(d) = digits(s) else { return false };
    if d.len() != 11 || d.iter().all(|v| *v == d[0]) {
        return false;
    }
    for n in [9, 10] {
        let sum: u32 = d[..n]
            .iter()
            .enumerate()
            .map(|(i, v)| (*v as u32) * (n + 1 - i) as u32)
            .sum();
        let r = sum % 11;
        if (if r < 2 { 0 } else { 11 - r }) != d[n] as u32 {
            return false;
        }
    }
    true
}
pub fn cnpj(s: &str) -> bool {
    let b = s.as_bytes();
    if b.len() != 14
        || !b[..12]
            .iter()
            .all(|x| x.is_ascii_uppercase() || x.is_ascii_digit())
        || !b[12..].iter().all(|x| x.is_ascii_digit())
        || b.iter().all(|x| *x == b[0])
    {
        return false;
    }
    for n in [12, 13] {
        let sum: u32 = b[..n]
            .iter()
            .rev()
            .enumerate()
            .map(|(i, v)| ((v - b'0') as u32) * (2 + i % 8) as u32)
            .sum();
        let r = sum % 11;
        if (if r < 2 { 0 } else { 11 - r }) != (b[n] - b'0') as u32 {
            return false;
        }
    }
    true
}
pub fn date(y: u32, m: u32, d: u32) -> bool {
    let leap = y % 4 == 0 && (y % 100 != 0 || y % 400 == 0);
    let max = match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 => {
            if leap {
                29
            } else {
                28
            }
        }
        _ => 0,
    };
    y >= 1 && d >= 1 && d <= max
}
pub fn za_id(s: &str) -> bool {
    if s.len() != 13 || !s.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    let y = s[..2].parse::<u32>().unwrap_or(0);
    let m = s[2..4].parse::<u32>().unwrap_or(0);
    let d = s[4..6].parse::<u32>().unwrap_or(0);
    (date(1900 + y, m, d) || date(2000 + y, m, d))
        && matches!(s.as_bytes()[10], b'0' | b'1')
        && luhn(s)
}
pub fn cn_id(s: &str) -> bool {
    let b = s.as_bytes();
    if b.len() != 18 || !b[..17].iter().all(|x| x.is_ascii_digit()) || !b[17].is_ascii() {
        return false;
    }
    let y = s[6..10].parse::<u32>().unwrap_or(0);
    let m = s[10..12].parse::<u32>().unwrap_or(0);
    let d = s[12..14].parse::<u32>().unwrap_or(0);
    if !date(y, m, d) || !(1800..=2099).contains(&y) || b[..6] == *b"000000" {
        return false;
    }
    let w = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2];
    let sum: usize = b[..17]
        .iter()
        .zip(w)
        .map(|(v, w)| ((v - b'0') as usize) * w)
        .sum();
    b[17].to_ascii_uppercase() == b"10X98765432"[sum % 11]
}
pub fn us_ssn(s: &str) -> bool {
    let Some(d) = digits(s) else { return false };
    if d.len() != 9 {
        return false;
    }
    let a = d[0] as u32 * 100 + d[1] as u32 * 10 + d[2] as u32;
    a != 0 && a != 666 && a < 900 && d[3..5] != [0, 0] && d[5..] != [0, 0, 0, 0]
}
pub fn uk_nino(s: &str) -> bool {
    let b = s.as_bytes();
    if b.len() != 9
        || !b[..2].iter().all(|v| v.is_ascii_uppercase())
        || !b[2..8].iter().all(|v| v.is_ascii_digit())
        || !matches!(b[8], b'A'..=b'D')
    {
        return false;
    }
    !b"DFIQUV".contains(&b[0])
        && !b"DFIQUVO".contains(&b[1])
        && ![b"BG", b"GB", b"NK", b"KN", b"TN", b"NT", b"ZZ"]
            .iter()
            .any(|p| b[..2] == **p)
}
pub fn in_pan(s: &str) -> bool {
    let b = s.as_bytes();
    b.len() == 10
        && b[..5].iter().all(|v| v.is_ascii_uppercase())
        && b[5..9].iter().all(|v| v.is_ascii_digit())
        && b[9].is_ascii_uppercase()
}
/// Registered subset: length and BBAN syntax only, not bank/account validity.
/// n = digit, a = ASCII upper case letter, c = alphanumeric.
pub const IBAN_PROFILES: &[(&str, &str)] = &[
    ("AT", "nnnnnnnnnnnnnnnn"),
    ("BE", "nnnnnnnnnnnn"),
    ("CH", "nnnnncccccccccccc"),
    ("DE", "nnnnnnnnnnnnnnnnnn"),
    ("ES", "nnnnnnnnnnnnnnnnnnnn"),
    ("FR", "nnnnnnnnnncccccccccccnn"),
    ("GB", "aaaannnnnnnnnnnnnn"),
    ("IE", "aaaannnnnnnnnnnnnn"),
    ("IT", "annnnnnnnnncccccccccccc"),
    ("NL", "aaaannnnnnnnnn"),
    ("PL", "nnnnnnnnnnnnnnnnnnnnnnnn"),
    ("PT", "nnnnnnnnnnnnnnnnnnnnn"),
    ("TR", "nnnnnncccccccccccccccc"),
    ("SA", "nncccccccccccccccccc"),
    ("AE", "nnnnnnnnnnnnnnnnnnn"),
    ("BR", "nnnnnnnnnnnnnnnnnnnnnnnac"),
];
pub fn iban(s: &str) -> bool {
    let b = s.as_bytes();
    if b.len() < 4
        || !b[..2].iter().all(|c| c.is_ascii_uppercase())
        || !b[2..4].iter().all(|c| c.is_ascii_digit())
    {
        return false;
    }
    let Some((_, shape)) = IBAN_PROFILES
        .iter()
        .find(|(cc, _)| cc.as_bytes() == &b[..2])
    else {
        return false;
    };
    if b.len() != shape.len() + 4 {
        return false;
    }
    for (x, fmt) in b[4..].iter().zip(shape.bytes()) {
        if !(match fmt {
            b'n' => x.is_ascii_digit(),
            b'a' => x.is_ascii_uppercase(),
            b'c' => x.is_ascii_uppercase() || x.is_ascii_digit(),
            _ => false,
        }) {
            return false;
        }
    }
    if b[2..4] == *b"00" || b[2..4] == *b"01" || b[2..4] == *b"99" {
        return false;
    }
    let mut rem = 0u32;
    for &x in b[4..].iter().chain(&b[..4]) {
        rem = if x.is_ascii_digit() {
            (rem * 10 + (x - b'0') as u32) % 97
        } else {
            (rem * 100 + (x - b'A' + 10) as u32) % 97
        };
    }
    rem == 1
}
