package sample
const TOP_LEVEL = 901
type Base struct {}
type Reader interface { PublicRead(value int) int }
type ExtendedReader interface { Reader }
type Sample struct { Base; mutable_field int }
func (s *Sample) PublicRead(value int) int { return value }
func (s *Sample) private_read() {}
func PublicStatic(value int) int { return value }
func private_static(value int) int { return value }
