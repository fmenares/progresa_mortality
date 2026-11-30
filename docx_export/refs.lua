-- Put the reference list where the placeholder paragraph is (before the exhibits).
function Para(el)
  if pandoc.utils.stringify(el) == "REFSPLACEHOLDER" then
    return {pandoc.Header(1, "References", {class="unnumbered"}), pandoc.Div({}, {id="refs"})}
  end
end
