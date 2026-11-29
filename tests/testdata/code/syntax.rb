TOP_LEVEL = 901
class Base
end
module Reader
end
class Sample < Base
  include Reader
  PUBLIC_LIMIT = 101
  PRIVATE_LIMIT = 103
  private_constant :PRIVATE_LIMIT
  def public_read(value = 1)
    value
  end
  def self.public_static(value)
    value
  end
  protected
  def protected_read
  end
  private
  def private_read
  end
  public
  def final_read(*values)
    values.length
  end
end
