`timescale 1ns/1ps
module campaign;
    reg clk=0, reset=1, start=0;
    reg [7:0] length, golden8;
    reg [3:0] golden4;
    integer limit, tick;

    always #5 clk=~clk;

    // Case 0 is healthy. Cases 1 to 22 follow the A3 fault-site order.
    for (genvar k=0; k<23; k=k+1) begin: cases
        localparam integer SITE=(k==0)?-1:(k-1)/2;
        wire busy,done,f4,f8;
        wire [7:0] state,s8;
        wire [3:0] s4;
        wire [2:0] y;
        reg [7:0] applied;
        reg [2:0] sampled;

        lbist #(.SITE(SITE),.STUCK(k==0?0:(k-1)%2)) dut
            (clk,reset,start,length,golden8,golden4,
             busy,done,f4,f8,state,s8,s4,y);

        // Record the response entering the registers, then their updated values.
        always @(posedge clk) if (!reset && busy) begin
            applied=state;
            sampled=y;
            #1;
            $display("R %0d %0d %h %h %h %h %b %b %b %b",
                     k,tick,applied,sampled,s4,s8,busy,done,f4,f8);
        end
    end

    initial begin
        if (!$value$plusargs("N=%d",limit) ||
            !$value$plusargs("G4=%h",golden4) ||
            !$value$plusargs("G8=%h",golden8))
            $fatal(1,"Missing arguments");

        if ($test$plusargs("wave")) begin
            $dumpfile("build/alias.vcd");
            $dumpvars(0,campaign);
        end

        @(negedge clk); reset=0; start=1; length=limit;
        @(negedge clk); start=0; length=0; golden4=0; golden8=0;
        for (tick=1; tick<=limit; tick=tick+1) @(negedge clk);
        @(posedge clk); #2;
        if (cases[0].done!==0 || cases[0].busy!==0)
            $fatal(1,"Idle timing");
        $finish;
    end
endmodule
