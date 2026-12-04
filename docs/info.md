# Digital Theremin

**Author:** Aryan Vats  
**Discord:** LazyTreeBranch  
**Language:** SystemVerilog  
**Clock Frequency:** 100 kHz  
**Tile Size:** Micro

## Overview

The Digital Theremin is a compact digital musical instrument that converts hand distance into continuously variable audio pitch using an ultrasonic distance sensor.

As a hand moves closer to or farther away from the sensor, the measured echo pulse changes, adjusting the generated audio frequency. This creates a theremin-like playing experience without requiring physical contact.

The design also includes four selectable digital voices, vibrato, and tremolo effects, allowing for a variety of electronic sounds using a single digital audio output.

## Features

- **Continuous Pitch Control:** Hand distance controls the generated audio frequency.
- **Four Selectable Voices:** Classic, Bright, Hollow, and Sci-Fi waveform styles.
- **Vibrato:** Optional periodic pitch modulation.
- **Tremolo:** Optional periodic audio gating effect.
- **Ultrasonic Trigger:** Generates a trigger pulse for the external distance sensor.
- **Compact Design:** Designed to fit within a TinyTapeout micro tile.

## Voice Modes

| Selection | Voice | Description |
|---|---|---|
| `00` | Classic | Standard square-wave theremin tone |
| `01` | Bright | Shorter-duty-cycle waveform |
| `10` | Hollow | Longer-duty-cycle waveform |
| `11` | Sci-Fi | Modulated, gated electronic tone |

## Pinout

### Inputs

| Pin | Signal | Description |
|---|---|---|
| `ui[0]` | ECHO | Ultrasonic sensor echo input |
| `ui[1]` | VIBRATO_ENABLE | Enables pitch vibrato |
| `ui[2]` | VOICE_SELECT_0 | Voice selection bit 0 |
| `ui[3]` | VOICE_SELECT_1 | Voice selection bit 1 |
| `ui[4]` | TREMOLO_ENABLE | Enables tremolo effect |

### Outputs

| Pin | Signal | Description |
|---|---|---|
| `uo[0]` | TRIG | Ultrasonic sensor trigger |
| `uo[1]` | AUDIO | Digital audio output |

## How It Works

The design periodically sends a trigger pulse to an external ultrasonic distance sensor. The sensor responds with an ECHO pulse whose duration represents the distance to the nearest object.

The Theremin measures the ECHO pulse and converts its duration into a pitch-control value. This value determines the period of a generated square wave, producing a continuous change in musical pitch as the hand moves.

The vibrato effect periodically adjusts the audio period to create pitch variation. Tremolo independently gates the audio signal to create a periodic volume-like effect.

The voice-selection inputs change the generated waveform's duty cycle and modulation behavior, producing four distinct digital sound styles.

## Hardware Requirements

- TinyTapeout chip containing the Digital Theremin
- Ultrasonic distance sensor
- Speaker or audio amplifier connected to the audio output
- Suitable power supply and clock source

**Note:** The audio output is a digital signal. An external amplifier or suitable audio interface is recommended when connecting it to a speaker.

## Project Goals

The goal of this project is to implement an interactive electronic musical instrument using a small digital ASIC. It combines sensor interfacing, digital signal generation, frequency modulation, and waveform shaping into a compact hardware design.

## Acknowledgments

A special thank you to [**Ken Pettit (@kdp1965)**](https://github.com/kdp1965) for the tremendous amount of help, guidance, and support throughout this project. His willingness to share his knowledge, answer questions, and help me work through challenges made a significant difference in the development of this design. I am very grateful for his time and encouragement.
