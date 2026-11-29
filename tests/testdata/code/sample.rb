module Services
  class Sample < Base
    LIMIT = 5
    def initialize(value)
      @value = value
    end
    def read(value = 2)
      value
    end
    def self.build(value)
      value
    end
    private
    def hidden(value)
      value
    end
  end
end
