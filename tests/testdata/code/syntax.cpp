const int TOP_LEVEL = 901;
class Base {};
class Reader { public: virtual int public_read(int value) const = 0; };
class Sample : public Base, public Reader {
public:
    static const int PUBLIC_LIMIT = 101;
    static constexpr int SECOND_LIMIT = 104;
    static const int FIRST_GROUPED_LIMIT = SECOND_LIMIT, SECOND_GROUPED_LIMIT = PUBLIC_LIMIT + 1;
    int mutable_field = 0;
    static int mutable_field_static;
    int public_read(int value = 1) const { return value; }
    static int public_static(int value) { return value; }
    virtual int abstract_read() const = 0;
    virtual int final_read() final { return 1; }
protected:
    static const int PROTECTED_LIMIT = 102;
    void protected_read() {}
private:
    static const int PRIVATE_LIMIT = 103;
    void private_read() {}
    static int private_static(int value) { return value; }
};
