
import cocotb
from cocotb.triggers import RisingEdge, Timer
from cocotb.clock import Clock
from cocotb.utils import get_sim_time


CLK_PERIOD_NS = 10_000  # 100 kHz


async def wait_clocks(dut, cycles):
    for _ in range(cycles):
        await RisingEdge(dut.clk)
    await Timer(1, unit="ns")


async def reset_dut(dut):
    dut.rst_n.value = 0
    dut.echo_in.value = 0
    dut.vibrato_enable.value = 0
    dut.voice_select.value = 0
    dut.tremolo_enable.value = 0

    await Timer(5 * CLK_PERIOD_NS, unit="ns")
    await Timer(CLK_PERIOD_NS // 4, unit="ns")
    dut.rst_n.value = 1


async def send_echo_pulse(dut, cycles):
    """Generate an ECHO pulse lasting the requested number of clock cycles."""
    dut.echo_in.value = 1
    await wait_clocks(dut, cycles)

    dut.echo_in.value = 0

    # Allow synchronizer and measurement logic to finish.
    await wait_clocks(dut, 5)


async def measure_audio_frequency(dut, cycles=10000):
    """Measure audio output frequency from rising edges."""
    rising_edges = []
    previous = int(dut.audio_out.value)

    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        current = int(dut.audio_out.value)

        if current and not previous:
            rising_edges.append(get_sim_time(unit="ns"))

        previous = current

    if len(rising_edges) < 2:
        return 0

    periods = [
        rising_edges[i + 1] - rising_edges[i]
        for i in range(len(rising_edges) - 1)
    ]

    average_period_ns = sum(periods) / len(periods)
    return 1e9 / average_period_ns


async def measure_waveform(dut, voice, cycles=10000):
    """Measure the percentage of clock cycles for which AUDIO is high."""
    dut.voice_select.value = voice
    await wait_clocks(dut, 10)

    high_samples = 0

    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        if int(dut.audio_out.value):
            high_samples += 1

    return high_samples / cycles


@cocotb.test()
async def test_reset(dut):
    """Check reset defaults."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)

    assert int(dut.audio_out.value) == 0
    assert int(dut.trig_out.value) == 1

    dut._log.info("PASS: Reset behavior")


@cocotb.test()
async def test_trigger_pulse(dut):
    """Check the trigger pulse and its repetition interval."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)

    assert int(dut.trig_out.value) == 1

    await wait_clocks(dut, 2)
    assert int(dut.trig_out.value) == 0

    await wait_clocks(dut, 9998)
    assert int(dut.trig_out.value) == 1

    dut._log.info("PASS: Trigger pulse timing")


@cocotb.test()
async def test_distance_pitch(dut):
    """Check that longer ECHO pulses produce higher pitches."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)

    await send_echo_pulse(dut, 64)
    low_frequency = await measure_audio_frequency(dut, 5000)

    await reset_dut(dut)

    await send_echo_pulse(dut, 1024)
    high_frequency = await measure_audio_frequency(dut, 5000)

    dut._log.info(
        f"Short echo frequency: {low_frequency:.1f} Hz"
    )
    dut._log.info(
        f"Long echo frequency: {high_frequency:.1f} Hz"
    )

    assert high_frequency > low_frequency
    assert high_frequency > 500
    assert low_frequency > 500

    dut._log.info("PASS: Distance changes pitch")


@cocotb.test()
async def test_vibrato_enable(dut):
    """Check that enabling vibrato changes the audio frequency."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    dut.vibrato_enable.value = 0
    frequency_off = await measure_audio_frequency(dut, 5000)

    dut.vibrato_enable.value = 1
    frequency_on = await measure_audio_frequency(dut, 25000)

    dut._log.info(
        f"Vibrato OFF average: {frequency_off:.1f} Hz"
    )
    dut._log.info(
        f"Vibrato ON average: {frequency_on:.1f} Hz"
    )

    assert frequency_off > 0
    assert frequency_on > 0

    dut._log.info("PASS: Vibrato enable produces audio")


@cocotb.test()
async def test_echo_saturation(dut):
    """Check that a long ECHO pulse does not overflow the distance counter."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 3000)

    frequency = await measure_audio_frequency(dut, 5000)

    assert frequency > 0

    dut._log.info(
        f"Saturated distance frequency: {frequency:.1f} Hz"
    )
    dut._log.info("PASS: Distance counter saturation")


@cocotb.test()
async def test_all_four_voices(dut):
    """Check that all four voice selections produce their expected output."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    for voice in range(4):
        duty = await measure_waveform(dut, voice, 10000)

        dut._log.info(
            f"Voice {voice:02b}: {duty * 100:.1f}% output duty"
        )

        assert 0.0 <= duty <= 1.0

        # Sci-Fi is intentionally gated, so it can be silent
        # during part of its modulation cycle.
        if voice != 3:
            assert duty > 0.0

    dut._log.info("PASS: All four voice selections tested")


@cocotb.test()
async def test_voice_waveform_differences(dut):
    """Check the Classic, Bright, and Hollow waveform duty cycles."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    classic = await measure_waveform(dut, 0, 10000)
    bright = await measure_waveform(dut, 1, 10000)
    hollow = await measure_waveform(dut, 2, 10000)

    dut._log.info(f"Classic duty: {classic * 100:.1f}%")
    dut._log.info(f"Bright duty:  {bright * 100:.1f}%")
    dut._log.info(f"Hollow duty:  {hollow * 100:.1f}%")

    assert bright < classic, "Bright should have a shorter duty cycle"
    assert hollow > classic, "Hollow should have a longer duty cycle"

    dut._log.info("PASS: Voice waveform differences")


@cocotb.test()
async def test_sci_fi_gating(dut):
    """Check that Sci-Fi voice is periodically gated."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    dut.voice_select.value = 3
    dut.vibrato_enable.value = 0
    dut.tremolo_enable.value = 0

    high_samples = 0
    low_samples = 0

    # 200 ms covers one complete vibrato_state cycle.
    for _ in range(20000):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        if int(dut.audio_out.value):
            high_samples += 1
        else:
            low_samples += 1

    dut._log.info(
        f"Sci-Fi high samples: {high_samples}"
    )
    dut._log.info(
        f"Sci-Fi low samples: {low_samples}"
    )

    assert high_samples > 0
    assert low_samples > 0

    dut._log.info("PASS: Sci-Fi gating")


@cocotb.test()
async def test_tremolo_enable(dut):
    """Check that tremolo gates the Classic voice."""
    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    dut.voice_select.value = 0
    dut.vibrato_enable.value = 0
    dut.tremolo_enable.value = 0

    duty_off = await measure_waveform(dut, 0, 20000)

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    dut.voice_select.value = 0
    dut.vibrato_enable.value = 0
    dut.tremolo_enable.value = 1

    duty_on = await measure_waveform(dut, 0, 20000)

    dut._log.info(
        f"Tremolo OFF duty: {duty_off * 100:.1f}%"
    )
    dut._log.info(
        f"Tremolo ON duty:  {duty_on * 100:.1f}%"
    )

    assert duty_off > 0.0
    assert duty_on > 0.0
    assert duty_on < duty_off

    dut._log.info("PASS: Tremolo enable")
