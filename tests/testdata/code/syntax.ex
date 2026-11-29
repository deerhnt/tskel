defmodule Sample do
  @public_limit 101
  def public_read(value \\ 1), do: value
  defp private_read(), do: :ok
  def public_static(value), do: value
  defp private_static(value), do: value
  defmacro build(value), do: value
  defmacrop private_macro(value), do: value
end
