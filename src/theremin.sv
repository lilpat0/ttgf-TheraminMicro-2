
module theremin (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       echo_in,
    input  logic       vibrato_enable,
    input  logic [1:0] voice_select,
    input  logic       tremolo_enable,
    output logic       trig_out,
    output logic       audio_out
);

    logic [13:0] timer;
    logic         vibrato_state;

    logic [6:0] echo_count;
    logic         measuring;
    logic         echo_meta, echo_sync;

    logic [5:0] half_period;
    logic [5:0] active_period;
    logic [5:0] audio_count;
    logic         audio_phase;

    logic [5:0] pulse_width;
    logic         voice_gate;

    // 20 us trigger every 100 ms
    assign trig_out = (timer < 14'd2);

    // Pitch modulation
    always_comb begin
        active_period = half_period;

        if (vibrato_enable) begin
            if (vibrato_state)
                active_period = half_period - 6'd3;
            else
                active_period = half_period + 6'd3;
        end
    end

    assign pulse_width = active_period >> 1;

    // Shared voice waveform selection
    always_comb begin
        case (voice_select)
            2'b00: voice_gate = 1'b1;

            // Bright: shorter duty cycle
            2'b01: voice_gate = (audio_count < pulse_width);

            // Hollow: longer duty cycle
            2'b10: voice_gate = (audio_count > pulse_width);

            // Sci-Fi: gated by vibrato state
            2'b11: voice_gate = vibrato_state;

            default: voice_gate = 1'b1;
        endcase
    end

    assign audio_out =
        audio_phase &&
        voice_gate &&
        (!tremolo_enable || vibrato_state);

    // Audio oscillator
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            audio_count <= 6'd0;
            audio_phase <= 1'b0;
        end else if (audio_count >= active_period) begin
            audio_count <= 6'd0;
            audio_phase <= ~audio_phase;
        end else begin
            audio_count <= audio_count + 1'b1;
        end
    end

    // Shared trigger and vibrato timer
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            timer         <= 14'd0;
            vibrato_state <= 1'b0;
        end else if (timer == 14'd9999) begin
            timer         <= 14'd0;
            vibrato_state <= ~vibrato_state;
        end else begin
            timer <= timer + 1'b1;
        end
    end

    // Ultrasonic echo synchronization and full-resolution measurement
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            echo_count  <= 7'd0;
            half_period <= 6'd53;
            echo_meta   <= 1'b0;
            echo_sync   <= 1'b0;
            measuring   <= 1'b0;
        end else begin
            echo_meta <= echo_in;
            echo_sync <= echo_meta;

            if (!measuring && echo_sync) begin
                measuring  <= 1'b1;
                echo_count <= 7'd0;
            end else if (measuring && echo_sync &&
                         timer[3:0] == 4'hf) begin
                if (echo_count != 7'd127)
                    echo_count <= echo_count + 1'b1;
            end else if (measuring && !echo_sync) begin
                measuring <= 1'b0;
                half_period <=
                    6'd53 - {1'b0, echo_count[6:2]};
            end
        end
    end

endmodule
