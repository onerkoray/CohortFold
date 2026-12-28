//! Strict streaming CSV state machine. Every append is checked before allocation.
use super::{Input, Limits, ScanError};
use std::io::BufRead;

#[derive(Clone, Copy, PartialEq, Eq)]
enum State {
    Start,
    Unquoted,
    Quoted,
    Closed,
}
pub(super) struct Parser<'a, R: BufRead> {
    input: &'a mut Input<R>,
    limits: Limits,
    delimiter: u8,
    first_record: bool,
}
impl<'a, R: BufRead> Parser<'a, R> {
    pub(super) fn new(input: &'a mut Input<R>, limits: Limits, delimiter: u8) -> Self {
        Self {
            input,
            limits,
            delimiter,
            first_record: true,
        }
    }
    fn push(&self, field: &mut Vec<u8>, b: u8) -> Result<(), ScanError> {
        if field.len() >= self.limits.cell_bytes {
            return Err(ScanError::CellLimit);
        }
        field.push(b);
        Ok(())
    }
    fn finish(&self, row: &mut Vec<Vec<u8>>, field: &mut Vec<u8>) -> Result<(), ScanError> {
        if row.len() >= self.limits.columns {
            return Err(ScanError::ColumnLimit);
        }
        row.push(std::mem::take(field));
        Ok(())
    }
    pub(super) fn record(&mut self) -> Result<Option<Vec<Vec<u8>>>, ScanError> {
        let mut state = State::Start;
        let mut row = Vec::new();
        let mut field = Vec::new();
        let mut raw = 0usize;
        let mut started = false;
        // Handle UTF-8 BOM before a quoted first header without changing other cells.
        let mut pending = Vec::new();
        if self.first_record {
            self.first_record = false;
            if let Some(b) = self.input.byte()? {
                pending.push(b);
                if b == 0xef {
                    if let Some(b) = self.input.byte()? {
                        pending.push(b);
                    }
                    if let Some(b) = self.input.byte()? {
                        pending.push(b);
                    }
                    if pending == [0xef, 0xbb, 0xbf] {
                        raw = 3;
                        pending.clear();
                    }
                }
            }
            pending.reverse();
        }
        loop {
            let next = match pending.pop() {
                Some(b) => Some(b),
                None => self.input.byte()?,
            };
            let Some(b) = next else {
                if !started {
                    return Ok(None);
                }
                if state == State::Quoted {
                    return Err(ScanError::InvalidCsv);
                }
                self.finish(&mut row, &mut field)?;
                return Ok(Some(row));
            };
            started = true;
            raw += 1;
            if raw > self.limits.row_bytes {
                return Err(ScanError::RowBytesLimit);
            }
            match (state, b) {
                (State::Quoted, b'"') => state = State::Closed,
                (State::Quoted, b) => self.push(&mut field, b)?,
                (State::Closed, b'"') => {
                    self.push(&mut field, b'"')?;
                    state = State::Quoted;
                }
                (_, b) if b == self.delimiter => {
                    self.finish(&mut row, &mut field)?;
                    state = State::Start;
                }
                (_, b'\n') => {
                    self.finish(&mut row, &mut field)?;
                    return Ok(Some(row));
                }
                (_, b'\r') => {
                    let next = match pending.pop() {
                        Some(b) => Some(b),
                        None => self.input.byte()?,
                    };
                    if next != Some(b'\n') {
                        return Err(ScanError::InvalidCsv);
                    }
                    if raw + 1 > self.limits.row_bytes {
                        return Err(ScanError::RowBytesLimit);
                    }
                    self.finish(&mut row, &mut field)?;
                    return Ok(Some(row));
                }
                (State::Start, b'"') => state = State::Quoted,
                (State::Closed, _) | (State::Unquoted, b'"') => return Err(ScanError::InvalidCsv),
                (State::Start, b) | (State::Unquoted, b) => {
                    self.push(&mut field, b)?;
                    state = State::Unquoted;
                }
            }
        }
    }
}
