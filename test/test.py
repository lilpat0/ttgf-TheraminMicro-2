
import cocotb
from cocotb.triggers import RisingEdge, Timer
from cocotb.clock import Clock
from cocotb.utils import get_sim_time


CLK_PERIOD_NS = 10_000  # 100 kHz

# TinyTapeout input mapping
ECHO = 1 << 0
VIBRATO = 1 << 1
VOICE_MASK = 3 << 2
TREMOLO = 1 << 4


# --------------------------------------------------
# Common helpers
# --------------------------------------------------

async def wait_clocks(dut, cycles):
    for _ in range(cycles):
        await RisingEdge(dut.clk)
    await Timer(1, unit="ns")


async def reset_dut(dut):
    dut.rst_n.value = 0
    dut.ui_in.value = 0

    await Timer(5 * CLK_PERIOD_NS, unit="ns")
    await Timer(CLK_PERIOD_NS // 4, unit="ns")

    dut.rst_n.value = 1
    await Timer(1, unit="ns")


def audio_value(dut):
    return (int(dut.uo_out.value) >> 1) & 1


def trig_value(dut):
    return int(dut.uo_out.value) & 1


def set_echo(dut, enabled):
    value = int(dut.ui_in.value)

    if enabled:
        value |= ECHO
    else:
        value &= ~ECHO

    dut.ui_in.value = value


def set_vibrato(dut, enabled):
    value = int(dut.ui_in.value)

    if enabled:
        value |= VIBRATO
    else:
        value &= ~VIBRATO

    dut.ui_in.value = value


def set_voice(dut, voice):
    value = int(dut.ui_in.value)
    value = (value & ~VOICE_MASK) | ((voice & 3) << 2)

    dut.ui_in.value = value


def set_tremolo(dut, enabled):
    value = int(dut.ui_in.value)

    if enabled:
        value |= TREMOLO
    else:
        value &= ~TREMOLO

    dut.ui_in.value = value


async def send_echo_pulse(dut, cycles):
    set_echo(dut, True)
    await wait_clocks(dut, cycles)

    set_echo(dut, False)

    # Allow synchronizer and measurement logic to finish.
    await wait_clocks(dut, 5)


async def measure_audio_frequency(dut, cycles=10000):
    """Measure AUDIO rising-edge frequency."""

    rising_edges = []
    previous = audio_value(dut)

    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        current = audio_value(dut)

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
    """Measure the fraction of clock cycles AUDIO is high."""

    set_voice(dut, voice)
    await wait_clocks(dut, 10)

    high_samples = 0

    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        if audio_value(dut):
            high_samples += 1

    return high_samples / cycles


# --------------------------------------------------
# Test 1: Reset
# --------------------------------------------------

@cocotb.test()
async def test_reset(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)

    assert audio_value(dut) == 0
    assert trig_value(dut) == 1

    dut._log.info("PASS: Reset behavior")


# --------------------------------------------------
# Test 2: Trigger timing
# --------------------------------------------------

@cocotb.test()
async def test_trigger_pulse(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)

    assert trig_value(dut) == 1

    await wait_clocks(dut, 2)
    assert trig_value(dut) == 0

    await wait_clocks(dut, 9998)
    assert trig_value(dut) == 1

    dut._log.info("PASS: Trigger pulse timing")


# --------------------------------------------------
# Test 3: Distance-to-pitch response
# --------------------------------------------------

@cocotb.test()
async def test_distance_pitch(dut):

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


# --------------------------------------------------
# Test 4: Vibrato
# --------------------------------------------------

@cocotb.test()
async def test_vibrato_enable(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    set_vibrato(dut, False)
    frequency_off = await measure_audio_frequency(dut, 5000)

    set_vibrato(dut, True)
    frequency_on = await measure_audio_frequency(dut, 25000)

    dut._log.info(
        f"Vibrato OFF average: {frequency_off:.1f} Hz"
    )

    dut._log.info(
        f"Vibrato ON average: {frequency_on:.1f} Hz"
    )

    assert frequency_off > 0
    assert frequency_on > 0

    dut._log.info("PASS: Vibrato enable")


# --------------------------------------------------
# Test 5: Echo counter saturation
# --------------------------------------------------

@cocotb.test()
async def test_echo_saturation(dut):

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

    dut._log.info("PASS: Echo counter saturation")


# --------------------------------------------------
# Test 6: All four voices
# --------------------------------------------------

@cocotb.test()
async def test_all_four_voices(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    for voice in range(4):

        duty = await measure_waveform(
            dut, voice, 10000
        )

        dut._log.info(
            f"Voice {voice:02b}: {duty * 100:.1f}% output duty"
        )

        assert 0.0 <= duty <= 1.0

        if voice != 3:
            assert duty > 0.0

    dut._log.info("PASS: All four voices")


# --------------------------------------------------
# Test 7: Voice waveform differences
# --------------------------------------------------

@cocotb.test()
async def test_voice_waveform_differences(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    classic = await measure_waveform(dut, 0, 10000)
    bright = await measure_waveform(dut, 1, 10000)
    hollow = await measure_waveform(dut, 2, 10000)

    dut._log.info(
        f"Standard duty: {classic * 100:.1f}%"
    )

    dut._log.info(
        f"Bright duty: {bright * 100:.1f}%"
    )

    dut._log.info(
        f"Hollow duty: {hollow * 100:.1f}%"
    )

    assert bright < classic
    assert hollow > classic

    dut._log.info("PASS: Voice waveform differences")


# --------------------------------------------------
# Test 8: Sci-Fi gating
# --------------------------------------------------

@cocotb.test()
async def test_sci_fi_gating(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    set_voice(dut, 3)
    set_vibrato(dut, False)
    set_tremolo(dut, False)

    high_samples = 0
    low_samples = 0

    # 200 ms covers one complete vibrato-state cycle.
    for _ in range(20000):

        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        if audio_value(dut):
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


# --------------------------------------------------
# Test 9: Tremolo
# --------------------------------------------------

@cocotb.test()
async def test_tremolo_enable(dut):

    cocotb.start_soon(
        Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    )

    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    # Standard voice, vibrato disabled, tremolo disabled.
    dut.ui_in.value = 0x00

    assert (int(dut.ui_in.value) & TREMOLO) == 0

    duty_off = await measure_waveform(
        dut, 0, 40000
    )

    # Reset so the modulation timer starts from zero.
    await reset_dut(dut)
    await send_echo_pulse(dut, 512)

    # Explicitly drive ui_in[4] HIGH.
    # All other controls remain LOW.
    dut.ui_in.value = 0x10

    await wait_clocks(dut, 2)

    assert (int(dut.ui_in.value) & TREMOLO) != 0

    dut._log.info(
        f"Tremolo input: ui_in = {int(dut.ui_in.value):08b}"
    )

    # Measure across two complete 200 ms tremolo cycles.
    duty_on = await measure_waveform(
        dut, 0, 40000
    )

    dut._log.info(
        f"Tremolo OFF duty: {duty_off * 100:.1f}%"
    )

    dut._log.info(
        f"Tremolo ON duty: {duty_on * 100:.1f}%"
    )

    assert 0.45 < duty_off < 0.55, (
        "Standard voice without tremolo should be approximately 50%"
    )

    assert 0.20 < duty_on < 0.30, (
        "Tremolo should reduce average duty to approximately 25%"
    )

    assert duty_on < duty_off

    dut._log.info("PASS: Tremolo enable")
