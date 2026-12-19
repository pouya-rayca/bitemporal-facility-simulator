//! Independent numerical check over the tabular projection exported by Python.
use std::io::{self, BufRead};

const WIDTH: usize = 2;
fn parse(line: &str) -> Result<Vec<f64>, String> {
    let values = line
        .split('\t')
        .map(|s| s.parse::<f64>().map_err(|_| format!("invalid number: {s}")))
        .collect::<Result<Vec<_>, _>>()?;
    if values.len() != WIDTH || !values.iter().all(|v| v.is_finite()) {
        return Err(format!("expected {WIDTH} finite numbers per row"));
    }
    Ok(values)
}

fn calculate(rows: &[Vec<f64>]) -> Result<Vec<(&'static str, f64)>, String> {
    let mut balances = std::collections::BTreeMap::new();
    for x in rows {
        if x[1].fract() != 0. || x[1].abs() > 9e15 {
            return Err("amount not exactly representable".into());
        }
        *balances.entry(x[0] as u64).or_insert(0_i128) += x[1] as i128;
    }
    let total = balances.values().sum::<i128>();
    let peak = balances.values().copied().max().unwrap_or(0).max(0);
    Ok(vec![
        ("net_snapshot_cents", total as f64),
        ("maximum_due_cents", peak as f64),
    ])
}

fn main() -> Result<(), String> {
    let mut rows = Vec::new();
    for (i, line) in io::stdin().lock().lines().enumerate() {
        let line = line.map_err(|e| e.to_string())?;
        rows.push(parse(&line).map_err(|e| format!("line {}: {e}", i + 1))?);
    }
    let metrics = calculate(&rows)?;
    for (key, value) in metrics {
        if !value.is_finite() {
            return Err(format!("non-finite output for {key}"));
        }
        println!("{key}\t{value:.17e}");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn invalid_width() {
        assert!(parse("").is_err());
        assert!(parse(&vec!["0"; WIDTH + 1].join("\t")).is_err())
    }
    #[test]
    fn rejects_nonfinite() {
        assert!(parse(&vec!["NaN"; WIDTH].join("\t")).is_err())
    }
    #[test]
    fn analytic_case() {
        assert_eq!(
            calculate(&[vec![0., 100.], vec![0., -50.], vec![1., 20.]]).unwrap()[1].1,
            50.
        );
    }
}
