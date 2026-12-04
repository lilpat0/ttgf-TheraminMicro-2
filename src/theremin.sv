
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
    logic vibrato_state;

    logic [6:0] echo_count;
    logic measuring;
    logic echo_meta, echo_sync;

    logic [5:0] half_period;
    logic [5:0] target_period;
    logic [5:0] active_period;
    logic [5:0] audio_count;
    logic audio_phase;

    logic [2:0] glide_timer;
    logic [1:0] tremolo_level;
    logic [1:0] sci_mod;

    logic [5:0] pulse_width;
    logic voice_audio;

    assign trig_out = ~(|timer[13:1]);

    // Pitch glide: update target on each completed measurement.
    // Move current period one count toward target periodically.
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            half_period <= 6'd53;
            glide_timer <= 3'd0;
        end else begin
            glide_timer <= glide_timer + 1'b1;

            if (&glide_timer) begin
                if (half_period < target_period)
                    half_period <= half_period + 1'b1;
                else if (half_period > target_period)
                    half_period <= half_period - 1'b1;
            end
        end
    end

    // Target pitch from measured echo duration
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            target_period <= 6'd53;
        else if (measuring && !echo_sync)
            target_period <= 6'd53 - {1'b0, echo_count[6:2]};
    end

    // Vibrato and Sci-Fi modulation
    always_comb begin
        active_period = half_period;

        if (vibrato_enable && vibrato_state) 
            active_period = active_period - 6'd3;
        else if (vibrato_enable)
            active_period = active_period + 6'd3;

        if (voice_select == 2'b11) begin
            if (sci_mod[1])
                active_period = active_period - 6'd1;
            else
                active_period = active_period + 6'd1;
        end
    end

    // Four-level tremolo envelope
    always_comb begin
        case (timer[13:12])
            2'b00: tremolo_level = 2'd0;
            2'b01: tremolo_level = 2'd1;
            2'b10: tremolo_level = 2'd2;
            2'b11: tremolo_level = 2'd3;
        endcase
    end

    assign pulse_width = active_period >> 1;

    // Voice selection
    always_comb begin
        case (voice_select)
            2'b00: voice_audio = audio_phase;

            2'b01: voice_audio =
                audio_phase && (audio_count < pulse_width);

            2'b10: voice_audio =
                audio_phase ||
                (!audio_phase &&
                 (audio_count != 0) &&
                 (audio_count <= pulse_width));

            2'b11: voice_audio =
                audio_phase;

            default: voice_audio = audio_phase;
        endcase
    end

    // Audio output with four-level tremolo
    assign audio_out =
        voice_audio &&
        (!tremolo_enable || (timer[13:12] != 2'b00));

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

    // Shared timing and modulation
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            timer         <= 14'd0;
            vibrato_state <= 1'b0;
            sci_mod       <= 2'd0;
        end else if (timer == 14'd9999) begin
            timer         <= 14'd0;
            vibrato_state <= ~vibrato_state;
            sci_mod       <= sci_mod + 1'b1;
        end else begin
            timer <= timer + 1'b1;
        end
    end

    // Ultrasonic echo synchronization and measurement
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            echo_count <= 7'd0;
            echo_meta  <= 1'b0;
            echo_sync  <= 1'b0;
            measuring  <= 1'b0;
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
                measuring <= 1'b0;
            end
        end
    end

endmodule
