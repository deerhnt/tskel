struct Sample { value: i32 }
trait Reader {
    const LIMIT: i32 = 5;
    fn read(&self, value: i32) -> String;
}
impl Sample {
    pub fn read(&self, value: i32) -> String { String::new() }
    fn hidden(&self) {}
}
pub async fn greet(value: i32) -> String { String::new() }
