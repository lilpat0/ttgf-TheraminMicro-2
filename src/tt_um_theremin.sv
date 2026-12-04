
module tt_um_theremin (
    input  logic [7:0] ui_in,
    output logic [7:0] uo_out,
    input  logic clk,
    input  logic rst_n
);

    theremin core (
        .clk            (clk),
        .rst_n          (rst_n),
        .echo_in        (ui_in[0]),
        .vibrato_enable (ui_in[1]),
        .voice_select   (ui_in[3:2]),
        .tremolo_enable (ui_in[4]),
        .trig_out       (uo_out[0]),
        .audio_out      (uo_out[1])
    );

    assign uo_out[7:2] = 6'b000000;

endmodule
