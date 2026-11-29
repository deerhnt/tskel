static const int TOP_LEVEL = 901;
struct Sample { int mutable_field; const int immutable_field; };
int public_read(int value) { return value; }
static int private_read(int value) { return value; }
static inline int private_static(const int *values, int count) { return count; }
