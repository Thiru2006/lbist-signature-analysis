// SITE=-1 selects the healthy circuit.
// Other values select one gate-output stem for stuck-at injection.
module adder #(parameter integer SITE=-1, STUCK=0)
    (input wire [4:0] x, output wire [2:0] y);

    function automatic inj(input integer site, input value);
        inj = (SITE == site) ? STUCK[0] : value;
    endfunction

    wire [1:0] a=x[4:3], b=x[2:1];
    wire cin=x[0];

    wire p0=inj(0,a[0]^b[0]);
    wire g0=inj(1,a[0]&b[0]);
    wire t0=inj(2,p0&cin);
    wire c1=inj(3,g0|t0);
    wire s0=inj(4,p0^cin);

    wire p1=inj(5,a[1]^b[1]);
    wire g1=inj(6,a[1]&b[1]);
    wire t1=inj(7,p1&c1);
    wire s1=inj(8,p1^c1);

    // Deliberately redundant because cout already includes g1.
    wire extra=inj(9,g1&c1);
    wire cout=inj(10,g1|t1|extra);

    assign y={cout,s1,s0};
endmodule

// The two circuits share their inputs. A detecting input makes mismatch=1.
module miter #(parameter integer SITE=0, STUCK=0)
    (input wire [4:0] x, output wire mismatch);

    wire [2:0] good, bad;
    adder ref_design(x,good);
    adder #(.SITE(SITE),.STUCK(STUCK)) faulty(x,bad);
    assign mismatch = |(good ^ bad);
endmodule
