class Sample : public Base {
public:
    static const int LIMIT = 5;
    Sample(int value) {}
    virtual const char *read(int value) const { return ""; }
    static int count(int value);
protected:
    void hidden(int value = 2);
};
int Sample::count(int value) { return value; }
