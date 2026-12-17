module lbist #(parameter integer SITE=-1, STUCK=0)(
    input wire clk, reset, start,
    input wire [7:0] length, golden8,
    input wire [3:0] golden4,
    output reg busy, done, fail4, fail8,
    output reg [7:0] state, sig8,
    output reg [3:0] sig4,
    output wire [2:0] response
);
    reg [7:0] remaining, expected8;
    reg [3:0] expected4;

    adder #(.SITE(SITE),.STUCK(STUCK)) cut(state[4:0],response);

    wire [3:0] next4 = {sig4[2:0],1'b0}
                     ^ (sig4[3] ? 4'h3 : 4'h0) ^ {1'b0,response};
    wire [7:0] next8 = {sig8[6:0],1'b0}
                     ^ (sig8[7] ? 8'h1d : 8'h0) ^ {5'b0,response};

    always @(posedge clk) begin
        if (reset) begin
            busy<=0; done<=0; fail4<=0; fail8<=0;
            state<=1; sig4<=0; sig8<=0;
            remaining<=0; expected4<=0; expected8<=0;
        end else begin
            done<=0;
            if (busy) begin
                state <= {state[6:0], ^(state & 8'hb8)};
                sig4<=next4;
                sig8<=next8;
                remaining<=remaining-1'b1;
                if (remaining==1) begin
                    busy<=0;
                    done<=1;
                    fail4<=next4!=expected4;
                    fail8<=next8!=expected8;
                end
            end else if (start && length!=0) begin
                state<=1; sig4<=0; sig8<=0;
                remaining<=length;
                expected4<=golden4; expected8<=golden8;
                busy<=1; fail4<=0; fail8<=0;
            end
        end
    end
endmodule
