const TOP_LEVEL: i32 = 901;
struct Sample { mutable_field: i32 }
trait Reader { fn read_contract(&self) -> i32; }
trait ExtendedReader: Reader {}
impl Reader for Sample {
    fn read_contract(&self) -> i32 { self.mutable_field }
}
impl ExtendedReader for Sample {}
impl Sample {
    pub const PUBLIC_LIMIT: i32 = 101;
    const PRIVATE_LIMIT: i32 = 103;
    pub fn public_read(&self, value: i32) -> i32 { value }
    fn private_read(&self) {}
    pub(crate) fn internal_read(&self) {}
    pub fn public_static(value: i32) -> i32 { value }
    fn private_static(value: i32) -> i32 { value }
    pub const fn constant_read(value: i32) -> i32 { value }
    pub unsafe fn unsafe_read(value: i32) -> i32 { value }
}
