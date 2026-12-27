" Used by test_vim.py: write the syntax group of every character of the current buffer to
" $SKEIN_GROUPS, one line of JSON for each line. A character outside every item gives ''.
let s:lines = []
for s:row in range(1, line('$'))
  let s:groups = []
  for s:column in range(1, strlen(getline(s:row)))
    call add(s:groups, synIDattr(synID(s:row, s:column, 1), 'name'))
  endfor
  call add(s:lines, json_encode(s:groups))
endfor
call writefile(s:lines, $SKEIN_GROUPS)
