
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

    // Shared 100 ms timer
    logic [13:0] timer;
    logic vibrato_state;

    // Ultrasonic measurement
    logic [6:0] echo_count;
    logic measuring;
    logic echo_meta;
    logic echo_sync;

    // Pitch generator
    logic [5:0] half_period;
    logic [5:0] active_period;
    logic [5:0] audio_count;
    logic audio_phase;

    // Pulse shaping
    logic [5:0] pulse_width;
    logic voice_audio;
    logic tremolo_state;

    // 20 us trigger every 100 ms
    assign trig_out = ~(|timer[13:1]);

    // Distance-controlled pitch with optional vibrato
    always_comb begin
        if (!vibrato_enable)
            active_period = half_period;
        else if (vibrato_state)
            active_period = half_period - 6'd3;
        else
            active_period = half_period + 6'd3;
    end

    // Pulse width for alternate voices
    assign pulse_width = active_period >> 1;

    // Four selectable waveforms
    always_comb begin
        case (voice_select)
            2'b00: voice_audio = audio_phase;

            // Bright: approximately 25% duty cycle
            2'b01: voice_audio =
                audio_phase && (audio_count < pulse_width);

            // Hollow: approximately 75% duty cycle
            2'b10: voice_audio =
                audio_phase ||
                (!audio_phase &&
                 (audio_count != 6'd0) &&
                 (audio_count <= pulse_width));

            // Sci-Fi: alternating carrier gating
            2'b11: voice_audio =
                audio_phase && vibrato_state;

            default: voice_audio = audio_phase;
        endcase
    end

    // Independent tremolo effect
    // 5 Hz full modulation, using the shared timer state
    assign tremolo_state = !tremolo_enable || vibrato_state;

    assign audio_out = voice_audio && tremolo_state;

    // Audio square-wave generator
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

    // Trigger timer and vibrato timing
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

    // Synchronize and measure ultrasonic ECHO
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

                if (!(&echo_count))
                    echo_count <= echo_count + 1'b1;

            end else if (measuring && !echo_sync) begin
                measuring   <= 1'b0;
                half_period <=
                    6'd53 - {1'b0, echo_count[6:2]};
            end
        end
    end

endmodule
