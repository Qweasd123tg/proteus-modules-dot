use std::{io::Read,path::Path,time::Instant,hint::black_box};
// UTF-8 policy for bounded raw-byte reads. A real EOF is not a budget cut.

/// Only a read stopped by a byte budget may omit an unfinished trailing scalar.
/// Invalid interior bytes are errors at either boundary. File metadata is not
/// evidence that the actual read stopped before EOF.
pub(crate) fn decode_read_bytes(
    bytes: &[u8],
    at_budget_boundary: bool,
) -> Result<&str, std::str::Utf8Error> {
    if at_budget_boundary {
        // An incomplete UTF-8 scalar occupies at most three trailing bytes.
        // Probe only that suffix before validating the (possibly large) prefix.
        let suffix_start = bytes.len().saturating_sub(3);
        if let Some(last) = bytes[suffix_start..]
            .iter()
            .rposition(|byte| byte & 0xc0 != 0x80)
        {
            let split = suffix_start + last;
            let suffix = &bytes[split..];
            if suffix[0] >= 0xc2
                && validate(suffix).is_err_and(|error| error.error_len().is_none())
                && let Ok(prefix) = validate(&bytes[..split])
            {
                return Ok(prefix);
            }
        }
    }
    // If the prefix was itself invalid, use the full input to preserve the
    // error length even when the first malformed scalar straddled the split.
    validate(bytes)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_budget_boundary_can_omit_an_incomplete_scalar() {
        for text in ["я", "€", "😀"] {
            let bytes = text.as_bytes();
            for end in 1..bytes.len() {
                assert!(decode_read_bytes(&bytes[..end], false).is_err());
                assert_eq!(decode_read_bytes(&bytes[..end], true).unwrap(), "");
                let mut prefixed = b"valid".to_vec();
                prefixed.extend_from_slice(&bytes[..end]);
                assert!(decode_read_bytes(&prefixed, false).is_err());
                assert_eq!(decode_read_bytes(&prefixed, true).unwrap(), "valid");
            }
        }
    }

    #[test]
    fn invalid_bytes_are_never_repaired_and_valid_text_is_borrowed() {
        for bytes in [
            &b"valid\xfftail"[..],
            &b"\xc0\xaf"[..],
            &b"\xed\xa0\x80"[..],
        ] {
            for boundary in [false, true] {
                assert!(decode_read_bytes(bytes, boundary).is_err());
            }
        }
        for boundary in [false, true] {
            assert_eq!(decode_read_bytes(b"", boundary).unwrap(), "");
            let bytes = "a😀z".as_bytes();
            let text = decode_read_bytes(bytes, boundary).unwrap();
            assert_eq!(text, "a😀z");
            assert_eq!(text.as_ptr(), bytes.as_ptr());
        }
    }
}

#[cfg(test)]
thread_local! {
    static VALIDATED_BYTES: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn validate(bytes: &[u8]) -> Result<&str, std::str::Utf8Error> {
    #[cfg(test)]
    VALIDATED_BYTES.with(|n| n.set(n.get() + bytes.len()));
    std::str::from_utf8(bytes)
}

#[cfg(test)]
#[test]
fn budget_cut_checks_the_large_prefix_only_once() {
    let mut bytes = vec![b'x'; 1024 * 1024];
    bytes.extend_from_slice(&"😀".as_bytes()[..3]);
    VALIDATED_BYTES.set(0);
    assert_eq!(decode_read_bytes(&bytes, true).unwrap().len(), 1024 * 1024);
    assert_eq!(VALIDATED_BYTES.get(), bytes.len());
}

#[cfg(test)]
#[test]
fn budget_cut_does_not_change_the_original_utf8_error() {
    let alphabet = [b'a', 0x80, 0xbf, 0xc0, 0xc2, 0xe0, 0xed, 0xf0, 0xf4, 0xff];
    for mut i in 0..10_000 {
        let mut bytes = [0; 4];
        for byte in &mut bytes {
            *byte = alphabet[i % 10];
            i /= 10;
        }
        let expected = match std::str::from_utf8(&bytes) {
            Err(error) if error.error_len().is_none() => {
                std::str::from_utf8(&bytes[..error.valid_up_to()])
            }
            result => result,
        };
        assert_eq!(decode_read_bytes(&bytes, true), expected, "{bytes:x?}");
    }
}

fn read_raw_prefix(
    path: &Path,
    limit: usize,
    original_bytes: usize,
    bytes: &mut Vec<u8>,
) -> Result<(bool, bool), String> {
    let mut file =
        std::fs::File::open(path).map_err(|e| format!("failed to open {}: {e}", path.display()))?;
    let start = bytes.len();
    let read_limit = limit.saturating_add(1);
    // Metadata is a capacity hint only. A growing file must still be read
    // through the actual budget probe, while tiny files need little scratch.
    bytes.reserve_exact(original_bytes.min(read_limit));
    file.by_ref()
        .take(read_limit as u64)
        .read_to_end(bytes)
        .map_err(|e| format!("failed to read {}: {e}", path.display()))?;
    let bytes_read = bytes.len() - start;
    let at_budget_boundary = bytes_read > limit;
    let truncated = at_budget_boundary || original_bytes > bytes_read;
    if at_budget_boundary {
        bytes.truncate(start + limit);
    }
    Ok((at_budget_boundary, truncated))
}

fn read_single_raw(
    path: &Path,
    header: [&str; 3],
    limit: usize,
    original_bytes: usize,
) -> Result<(String, bool), String> {
    let header_len: usize = header.iter().map(|part| part.len()).sum();
    let mut bytes = Vec::with_capacity(header_len + original_bytes.min(limit.saturating_add(1)));
    for part in header {
        bytes.extend_from_slice(part.as_bytes());
    }
    let (at_budget_boundary, truncated) = read_raw_prefix(path, limit, original_bytes, &mut bytes)?;
    let text = match String::from_utf8(bytes) {
        Ok(text) => text,
        Err(error) => {
            let mut bytes = error.into_bytes();
            let valid = decode_read_bytes(&bytes[header_len..], at_budget_boundary)
                .map_err(|e| format!("failed to decode {} as UTF-8: {e}", path.display()))?
                .len();
            bytes.truncate(header_len + valid);
            String::from_utf8(bytes).expect("UTF-8 header and checked raw body")
        }
    };
    Ok((text, truncated))
}


fn read_single_raw_witness(
    path: &Path,
    header: [&str; 3],
    limit: usize,
    original_bytes: usize,
) -> Result<(String, bool), String> {
    let header_len: usize = header.iter().map(|part| part.len()).sum();
    let mut bytes = Vec::with_capacity(header_len + original_bytes.min(limit.saturating_add(1)));
    for part in header {
        bytes.extend_from_slice(part.as_bytes());
    }
    let (at_budget_boundary, truncated) = read_raw_prefix(path, limit, original_bytes, &mut bytes)?;
    let text = match String::from_utf8(bytes) {
        Ok(text) => text,
        Err(error) => {
            let failure = error.utf8_error();
            let mut bytes = error.into_bytes();
            let valid = if at_budget_boundary && failure.error_len().is_none() {
                // The checked UTF-8 header and valid prefix are already
                // certified by the owned conversion's incomplete-tail error.
                failure.valid_up_to()
            } else {
                header_len + decode_read_bytes(&bytes[header_len..], at_budget_boundary)
                    .map_err(|e| format!("failed to decode {} as UTF-8: {e}", path.display()))?
                    .len()
            };
            bytes.truncate(valid);
            String::from_utf8(bytes).expect("UTF-8 header and checked raw body")
        }
    };
    Ok((text, truncated))
}


fn main(){
 let args:Vec<_>=std::env::args().collect();
 let p=Path::new("/tmp/modules-utf8-witness/input.txt");
 if args[1]=="test"{
 let mut tested=0;
 let alphabet=[b'a',0x80,0xbf,0xc0,0xc2,0xe0,0xed,0xf0,0xf4,0xff];
 for mut n in 0..10000{
  let mut bytes=[0;4];for b in &mut bytes{*b=alphabet[n%10];n/=10;}
  std::fs::write(p,bytes).unwrap();
  for lim in 0..6{let h=["== ","🦀"," ==\n"];assert_eq!(read_single_raw(p,h,lim,4),read_single_raw_witness(p,h,lim,4));tested+=1;}
 }
 println!("parity={tested}");return;
 }
 let m=&args[1];let variant=&args[2];let n:usize=args[3].parse().unwrap();
 let (s,lim)=match m.as_str(){
 "cyrillic"=>("Я".repeat(60_000),100*1024-1),
 "cjk"=>("界".repeat(40_000),100*1024),
 "emoji"=>("🦀".repeat(30_000),100*1024-1),
 "mixed"=>("hello Привет world 🦀".repeat(6000),100*1024-1),
 "valid"=>("Я".repeat(60_000),100*1024),
 "small"=>("hello".repeat(100),99),
 _=>panic!()
 };
 std::fs::write(p,&s).unwrap();
 let header=["== ","🦀"," ==\n"];
 let go=||match variant.as_str(){"old"=>read_single_raw(p,header,lim,s.len()).unwrap(),"new"=>read_single_raw_witness(p,header,lim,s.len()).unwrap(),_=>panic!()};
 assert_eq!(read_single_raw(p,header,lim,s.len()),read_single_raw_witness(p,header,lim,s.len()));
 for _ in 0..10{black_box(go());}
 let ticks=||{let s=std::fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()};let before=ticks();let start=Instant::now();for _ in 0..n{black_box(go());}let used=ticks()-before;
 println!("{m} {variant} {:.2} {:.3}",start.elapsed().as_nanos() as f64/n as f64/1000.0,used as f64*10000.0/n as f64);
}
