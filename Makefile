.RECIPEPREFIX := >
.PHONY: verify
verify:
>python3 verify.py
>test -s build/alias.vcd
>yosys -Q -q -p 'read_verilog -sv rtl/adder.sv rtl/lbist.sv; synth -top lbist -flatten -noabc; check -assert; tee -o build/synth.json stat -json'
>python3 -c 'import json; print("Healthy integrated LBIST, generic cells:", json.load(open("build/synth.json"))["design"]["num_cells"])'
