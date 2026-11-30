# --- Word count printed in main.tex -------------------------------------
# Mimics the AEA word-count tool, which counts the words in a PDF: build
# main_count.tex (main body, equations and footnotes only; no title,
# abstract, acknowledgements, references or exhibits) and count the words
# pdftotext extracts from it, ignoring page numbers. The result goes to
# wordcount.tex, which main.tex prints on its title page.
#
# If pdftotext is not available, fall back to texcount, which skips
# citations and math and so counts roughly 400 fewer words than AEA.
#
# This runs once per latexmk call, before compiling. main_count.tex reads
# its table and figure numbers from main.aux, so they come from the
# previous build of main.tex.
unless ($ENV{WORDCOUNT_RUNNING}) {
    local $ENV{WORDCOUNT_RUNNING} = 1;   # the nested latexmk call skips this block
    # Copy the main text of main.tex (between %<*body> and %</body>) into
    # main_count_body.tex, which main_count.tex reads.
    if (open(my $in, '<', 'main.tex')) {
        local $/; my $tex = <$in>; close $in;
        if ($tex =~ /^%<\*body>\n(.*?)^%<\/body>/ms) {
            if (open(my $out, '>', 'main_count_body.tex')) { print $out $1; close $out; }
        }
    }
    my $line;
    if (system("command -v pdftotext >/dev/null 2>&1") == 0
        && system("latexmk -pdf -silent main_count.tex >/dev/null 2>&1") == 0
        && -e "main_count.pdf") {
        my $text = `pdftotext -enc UTF-8 main_count.pdf - 2>/dev/null`;
        $text =~ s/^\s*\d+\s*$//mg;        # drop page numbers
        my $n = grep { length } split(/\s+/, $text);
        $line = "$n words (main text and footnotes, AEA method)";
    } else {
        my $n = `texcount -utf8 -inc -sum -1 -q main.tex 2>/dev/null`;
        ($n) = $n =~ /(\d+)/;
        $line = defined $n ? "$n words (texcount; AEA counts about 400 more)" : "N/A";
    }
    if (open(my $fh, '>', 'wordcount.tex')) { print $fh "$line\n"; close $fh; }
}
