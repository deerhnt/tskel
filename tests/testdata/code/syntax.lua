local TOP_LEVEL = 901
local Sample = { mutable_field = 0 }
function Sample:public_read(value) return value end
function Sample.public_static(value) return value end
local function private_read(value) return value end
local function private_static(...) return ... end
