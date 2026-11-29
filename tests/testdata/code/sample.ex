defmodule Sample do
  @moduledoc "Reads values."
  @doc "Reads a value."
  def read(value \\ 2), do: value
  defp hidden(value), do: value
  defmacro build(value), do: value
end
