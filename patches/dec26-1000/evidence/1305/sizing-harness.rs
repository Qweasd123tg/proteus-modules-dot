#![allow(dead_code)]
use std::hint::black_box;
use std::time::Instant;
mod escape {
pub fn byte_mask<const BYTE: u8>(word: u64) -> u64 {
    let word = word ^ u64::from_le_bytes([BYTE; 8]);
    const LOW: u64 = 0x7f7f_7f7f_7f7f_7f7f;
    !(((word & LOW) + LOW) | word | LOW)
}

 }
fn literal_prefix(source: &str) -> usize {
    // Single-byte character searches can skip long runs without
    // decoding Unicode; each match is itself a safe UTF-8 boundary.
    ['&', '"', '<', '>']
        .into_iter()
        .fold(source.len(), |end, special| {
            source[..end].find(special).unwrap_or(end)
        })
}

// Extra encoded bytes for escape::push::<ATTRIBUTE>. This is only a size
// hint; the renderer still escapes both attributes and text in one place.
fn attribute_escape_extra(source: &str) -> usize {
    // Keep the sizing pass branch-free, including for non-ASCII bytes.
    const EXTRA: [u8; 256] = {
        let mut lengths = [0; 256];
        lengths[b'"' as usize] = 5; // &quot;
        lengths[b'&' as usize] = 4; // &amp;
        lengths[b'<' as usize] = 3; // &lt;
        lengths[b'>' as usize] = 3; // &gt;
        lengths
    };
    if source.len() >= 4096 {
        let (words, tail) = source.as_bytes().as_chunks::<8>();
        let wide = words.iter().map(|word| {
            let word = u64::from_le_bytes(*word);
            let quotes = escape::byte_mask::<b'"'>(word) >> 7;
            let ampersands = escape::byte_mask::<b'&'>(word) >> 7;
            let angles = (escape::byte_mask::<b'<'>(word) | escape::byte_mask::<b'>'>(word)) >> 7;
            // Every lane contributes at most 5; summing eight lanes fits
            // in one byte, so multiply-and-shift has no cross-lane carry.
            let weights = quotes * 5 + ampersands * 4 + angles * 3;
            (weights.wrapping_mul(0x0101_0101_0101_0101) >> 56) as usize
        }).sum::<usize>();
        return wide + tail.iter().map(|&byte| usize::from(EXTRA[usize::from(byte)])).sum::<usize>();
    }
    source
        .bytes()
        .map(|byte| usize::from(EXTRA[usize::from(byte)]))
        .sum()
}


fn old_layout(source:&str)->(usize,usize){
 let start=literal_prefix(source);
 (start,attribute_escape_extra(&source[start..]))
}
fn new_layout(source:&str)->(usize,usize){
 let bytes=source.as_bytes();
 let (words,tail)=bytes.as_chunks::<8>();
 for (i,w) in words.iter().enumerate() {
  let word=u64::from_le_bytes(*w);
  let mask=escape::byte_mask::<b'&'>(word)|escape::byte_mask::<b'"'>(word)
       |escape::byte_mask::<b'<'>(word)|escape::byte_mask::<b'>'>(word);
  if mask!=0 {
    let first=i*8+mask.trailing_zeros() as usize/8;
    return (first,attribute_escape_extra(&source[first..]));
  }
 }
 let first=words.len()*8+tail.iter().position(|b|matches!(b,b'&'|b'"'|b'<'|b'>')).unwrap_or(tail.len());
 (first,attribute_escape_extra(&source[first..]))
}
fn main(){
 let mut fixtures=vec![];
 for sz in [16384,262144,4194304]{
   fixtures.push((format!("{sz}-literal"), "x".repeat(sz)));
   fixtures.push((format!("{sz}-end"), format!("{}&<>\"","x".repeat(sz-4))));
   fixtures.push((format!("{sz}-middle"), format!("{}&<>\"{}","x".repeat(sz/2),"x".repeat(sz/2-4))));
   fixtures.push((format!("{sz}-dense"), "&<>\"".repeat(sz/4)));
   fixtures.push((format!("{sz}-unicode"), "Рус🧪字".repeat(sz/14)));
 }
 for (name,source) in fixtures {
  assert_eq!(old_layout(&source),new_layout(&source),"{name}");
  let loops=(16*1024*1024/source.len()).max(4);
  for i in 0..7 {
   let mut t=[0.;2];
   for j in 0..2 {
     let old=(i+j)%2==0;let t0=Instant::now();for _ in 0..loops {black_box(if old{old_layout(black_box(&source))}else{new_layout(black_box(&source))});}
     t[usize::from(!old)]=t0.elapsed().as_nanos()as f64/loops as f64;
   }
   println!("{name} {i} {:.2} {:.2}",t[0],t[1]);
  }
 }
}
