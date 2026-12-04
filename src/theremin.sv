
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

    // --------------------------------------------------
    // Shared timing
    // 100 kHz clock
    // 10,000 clocks = 100 ms
    // --------------------------------------------------

    logic [13:0] timer;
    logic        vibrato_state;

    assign trig_out = (timer < 14'd2);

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

    // --------------------------------------------------
    // Ultrasonic measurement
    // Two-stage ECHO synchronizer
    // Full 7-bit measurement resolution preserved
    // --------------------------------------------------

    logic [6:0] echo_count;
    logic       measuring;
    logic       echo_meta;
    logic       echo_sync;

    logic [5:0] half_period;
    logic [5:0] active_period;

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

    // --------------------------------------------------
    // Pitch and vibrato
    // --------------------------------------------------

    always_comb begin
        active_period = half_period;

        if (vibrato_enable) begin
            if (vibrato_state)
                active_period = half_period - 6'd3;
            else
                active_period = half_period + 6'd3;
        end
    end

    // --------------------------------------------------
    // Audio oscillator
    // --------------------------------------------------

    logic [5:0] audio_count;
    logic       audio_phase;
    logic [5:0] pulse_width;

    always_comb begin
        pulse_width = active_period >> 1;
    end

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

    // --------------------------------------------------
    // Four voice waveforms
    // --------------------------------------------------

    logic voice_gate;

    always_comb begin
        case (voice_select)

            // Classic: square wave
            2'b00:
                voice_gate = audio_phase;

            // Bright: short duty cycle
            2'b01:
                voice_gate =
                    audio_phase &&
                    (audio_count < pulse_width);

            // Hollow: extended duty cycle
            2'b10:
                voice_gate =
                    audio_phase ||
                    ((audio_count != 6'd0) &&
                     (audio_count <= pulse_width));

            // Sci-Fi: periodically gated square wave
            2'b11:
                voice_gate =
                    audio_phase && vibrato_state;

            default:
                voice_gate = audio_phase;

        endcase
    end

    // --------------------------------------------------
    // Tremolo
    // --------------------------------------------------

    assign audio_out =
        voice_gate &&
        (!tremolo_enable || vibrato_state);

endmodule
