package sample
type Sample struct { value int }
type Reader interface { Read(value int) string }
func (s *Sample) Read(value int) string { return "" }
func greet(first, second string) (string, error) { return first, nil }
