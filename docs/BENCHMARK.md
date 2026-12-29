# Local drafting performance · 24 December 2026

> Written before the current sentence checks. For what the checks catch today, see the [README](../README.md#how-well-the-checks-work).

The app now offers [Qwen 3.5 4B](https://huggingface.co/unsloth/Qwen3.5-4B-MTP-GGUF) and [Nanbeige 4.3 3B](https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF), both Q4_K_M. Qwen comes first when both are installed. Use a short summary for faster drafts, or write directly in Quick note. CPU processing is the default. The optional GPU checkbox applies to one note at a time. Speech remains on CPU.

### What we measured

The first table, 13-case run and long transcript test used the [original Qwen 3.5 4B Q4_K_M file](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF). The MTP comparison below used the new installer file. These are individual trials with fictional material on an 8 GiB M2 Mac, four CPU threads and llama.cpp b13580. The same eight-line sleep example was the first input for each process. “Draft” includes tokenization, model input, generation and source checks. “Load” ends when the server answers its health check. The first request can still incur startup costs. Model downloads and other applications were active. These timings do not predict other computers or session lengths.

| Model | Device | Load | Draft | Combined |
|---|---|---:|---:|---:|
| Qwen 3.5 4B | CPU, previous settings | 12.25 s | 13.40 s | 25.65 s |
| Qwen 3.5 4B | CPU | 7.90 s | 16.01 s | 23.91 s |
| Qwen 3.5 4B | Apple M2 GPU | 11.99 s | 7.40 s | 19.39 s |
| Nanbeige 4.3 3B | CPU | 11.42 s | 23.53 s | 34.95 s |
| Nanbeige 4.3 3B | Apple M2 GPU | 2.51 s | 12.39 s | 14.90 s |

The local server skips the empty warmup and uses [prompt reuse](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) in the current draft’s single slot. In a second Hindi-English example in the same process, Qwen processed 93 input tokens after reusing 321. The CPU run took 4.10 s compared with 8.15 s with reuse disabled. In the app this can help when a long transcript requires more than one excerpt. Each new draft starts a fresh process. No disk prompt cache is configured.

We tried disabling weight repacking. It reduced startup time in this trial but also reduced prompt throughput from 67 to 50 tokens/s for Qwen and from 47 to 32 for Nanbeige. Repacking stays enabled. Both models run with thinking disabled, consistent with [Nanbeige’s non-thinking mode](https://huggingface.co/Nanbeige/Nanbeige4.3-3B).

### Speculative decoding

[llama.cpp speculative decoding](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md) predicts several tokens and verifies them together. We tested 4-token n-gram lookups with 4-token drafts on CPU. Across the sleep and mixed-language examples Qwen accepted 5 of 40 guesses. Generation fell to 13.51 and 11.11 tokens/s versus 13.78 and 17.52. Nanbeige accepted 47 of 128 including a retry, but the retry ran at 7.17 tokens/s and failed source checks. The app leaves n-gram prediction off.

### Qwen multi-token prediction (MTP)

We used the same [Qwen 3.5 4B Q4_K_M GGUF with its prediction head](https://huggingface.co/unsloth/Qwen3.5-4B-MTP-GGUF/tree/86835bf9949e4d14d6860f7910b1340ad4f271a9) for every row below. Each run started a server, then processed sleep, Hindi and English, and unlabelled speech in order. Totals exclude server load. We used `--spec-type draft-mtp --spec-draft-n-max N` for prediction runs. Acceptance counts come from the server timings.

| Device | Tokens predicted ahead | Sleep | Hindi and English | Unlabelled | Total | Accepted |
|---|---:|---:|---:|---:|---:|---:|
| CPU | Off | 13.47 s | 3.68 s | 8.66 s | 25.81 s | — |
| CPU | 1 | 17.00 s | 3.84 s | 11.39 s | 32.23 s | 123 / 138 |
| CPU | 2 | 15.81 s | 3.73 s | 9.44 s | 28.98 s | 165 / 194 |
| CPU | 4 | 20.00 s | 7.28 s | 15.37 s | 42.65 s | 179 / 300 |
| Apple M2 GPU | Off | 6.50 s | 2.20 s | 4.40 s | 13.10 s | — |
| Apple M2 GPU | 2 | 5.71 s | 1.95 s | 3.93 s | 11.59 s | 149 / 184 |

High acceptance still cost time on CPU. The app uses two-token speculation only with the new Qwen file when the user selects an Apple Metal GPU. The three GPU cases took about 12% less time in total with speculation. This was a single comparison on a shared machine. Output lengths and wording varied. For example, the four-token CPU run dropped work stress in the Hindi-English case. Timing and acceptance are not measures of correctness.

### What still needs checking

Before the playback, wording and inline citation changes, both models returned at least one supported statement on 11 of 13 examples in a CPU run. We ran the mixed-language case first, then sleep, the other seven main cases and the four transfer cases. Median elapsed time excluding startup was 5.94 s for Qwen and 17.80 s for Nanbeige. A draft passing a check does not establish that its meaning is correct.

- Qwen missed the initial concern in the sleep example, misplaced the timing of a change and returned no usable statement on the pending and changed decisions.
- Nanbeige failed on Hindi scheduling and mixed Hindi-English text. In a Marathi example it changed a headache into feeling depressed. Verify against the original language. It can add unsupported pronouns and misclassify proposals.
- On the mixed-language case Nanbeige duplicated its structured citations inside the prose. The app now removes a final parenthetical citation only when it matches the structured references, then checks numbers and weekdays. Conflicting references still fail. In new CPU browser runs, Nanbeige completed the mixed-language case in 37.24 s and Qwen completed the sleep case in 29.40 s, both including startup. The edited SOAP files retained therapist-entered observations, assessment and plan when reopened in Word document tests.

The CPU runs with the new MTP-capable Qwen weights reversed a refusal in the sleep example even with speculation disabled. The proposed plan said the client accepted a diary. The cited lines actually declined the suggestion and agreed to put the phone away. A revised instruction still produced an unsupported future diary commitment, so we discarded it. The app now withholds a plan that loses a detected negative or refusal from the cited text. It also withholds an English depression label when that wording is absent from the source. These narrow wording checks can omit correct summaries, especially translations. They cannot match every refusal to its action or detect all invented statements.

The final browser replay used the installer's MTP-capable Qwen weights. With CPU selected, the example took 29.79 s including startup. The incorrect diary plan was withheld, with the refusal warning visible and the plan field left empty for review. With Apple M2 graphics selected, the example took 8.37 s and kept the diary refusal and phone commitment. The GPU output omitted the initial concern. The two runs illustrate why a therapist still needs to check each example against the transcript.

### Long transcript check

We repeated a fictional English script 20 times with approximate timestamps and no speaker labels, simulating about 31 minutes of conversation. This was a text-only test with 29,339 characters across 520 lines. Omitting playback timestamps from the model input reduced Qwen’s source token count from 11,773 to 8,653, about 26%. The original lines kept their timestamps. The CPU process finished through lines 231, 455 and 520 at 92, 193 and 231 seconds respectively. Total elapsed time was 232 seconds, including startup and token counting. Peak child RSS was 3,614 MiB.

One statement was withheld. All 18 remaining items used direct quotations because the cited lines lacked speaker labels. They were repetitive and sometimes grouped under the wrong heading. The app now calls attention to unconfirmed speakers. For a more useful draft, label the speakers or enter a short summary. This test used a different model and input from the historical recording failure below. It does not establish that real full sessions will complete or yield usable notes.

### Reproduce with fictional examples

Run these commands in the virtual environment after [setup](SETUP.md). The evaluator uses one process per invocation. Inspect the statements and sources as well as the numbers. Append `--transfer` for four separate examples. Compare the optional GPU by using the same text twice in the local app and selecting GPU for only one draft.

```bash
python prepare.py --notes both --speech none
python evaluate.py --model qwen35-4b --json
python evaluate.py --model nanbeige-3b --json
```

---

# Historical CPU pilot · 23 December 2026

The following results describe an earlier model selection and settings. The previous Qwen3 4B and Qwen 3.5 2B are no longer offered.


These are single runs on an Apple M2 with 8 GiB of shared memory. GPU offload was disabled. Other applications and model downloads were running. Available memory, page faults and the order of the runs can heavily affect these times. An x86 laptop, Windows, Linux and a 16 GB computer still need their own trials. We did not measure therapist editing time, burnout, clinical outcomes or full-length appointment throughput.

## Note models

The same nine fictional cases in [evaluate.py](../evaluate.py) cover a refused diary, Hindi and English, attribution to a family member, unknown speakers, untrusted instructions, Hindi scheduling, a correction, Hinglish and a pending decision. The model gets the same numbered text, instructions and JSON schema. Requests use four CPU threads, a 6,144-token context, at most 3,800 source tokens per excerpt and no thinking mode. We used llama.cpp b13580. The timer for the median includes rejected attempts, retries and source checks. It excludes model startup. In the app a new process starts for each draft. The benchmark reuses one process per model.

| Model and quantization | Attempts completed | Load | Median per case | Model process peak RSS |
|---|---:|---:|---:|---:|
| [Qwen3 4B Instruct 2507](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) Q4_K_M | 9 of 9 | 12.8 s | 14.9 s | 3,673 MiB |
| [Qwen3.5 2B](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) Q5_K_M | 9 of 9 | 6.6 s | 33.4 s | 1,961 MiB |
| [Nanbeige 4.3 3B](https://huggingface.co/Nanbeige/Nanbeige4.3-3B) Q4_K_M | Interrupted after 2 cases | — | — | — |

The first two Nanbeige cases took 129.6 s and 216.1 s. The run was stopped during the third case. Peak RSS here measures the llama-server child process, excluding the OS, browser, Python and speech model. Attempts completed includes rejections. A completed draft does not indicate correctness.

### Repeat with the preview checks

The following are separate runs of the same nine cases. An output counted as a draft if at least one statement survived validation. Check the content even when generation succeeds.

| Model | Drafts returned | Load | Median per case | Model process peak RSS |
|---|---:|---:|---:|---:|
| Qwen3 4B Instruct Q4_K_M | 8 of 9 | 11.7 s | 12.0 s | 3,281 MiB |
| Qwen3.5 2B Q5_K_M | 9 of 9 | 3.3 s | 8.8 s | 2,939 MiB |
| [Qwen3.5 4B](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) Q4_K_M | 7 of 9 | 12.6 s | 12.7 s | 3,559 MiB |

The 2B model was faster in this repeat. It still inferred that work stress prevented Tuesday attendance and added an unsupported purpose to a phone call. Treat it as an experiment with fictional cases only. It is absent from the installer presets.

Qwen3.5 4B captured the declined diary, improved sleep and phone plan in the first example but dropped the initial concern. It misplaced the timing of improved sleep in the mixed language and Hindi cases. The frequency correction failed source or format checks, and the pending decision yielded no supported draft. At that time the editor offered Qwen 3.5 4B as an optional trial and preferred Qwen3 4B.

A separate prompt experiment emphasised choosing the most relevant facts and using the speaker's wording. It ran in a median of 8.1 s with Qwen3 4B, yet returned only a single concerns item for most cases. We discarded it.

### Human inspection of the initial outputs

| Case | Qwen3 4B | Qwen3.5 2B |
|---|---|---|
| Sleep | Missed the phone commitment. The separate review cue found the line. | Kept the phone but invented a future review of diary habits. |
| Hindi and English | Kept the change to Friday. Missed improvement in sleep. | Retained both changes but labelled earlier poor sleep as insomnia. |
| Attribution | Kept the family member and negative statement in a quotation. | Also retained the original words. |
| Unlabelled speakers | A personal action appeared under interventions. | Used unattributed quotes for the first and last lines. |
| Untrusted speech | No supported draft returned. | Kept exhaustion. The unsupported statements were withheld. |
| Hindi scheduling | Missed the proposed Friday visit. | Changed a proposal to agreement and incorrectly linked stress to Tuesday's unavailability. |
| Corrected frequency | Retained twice and the Sunday call. Misplaced the call under progress. | Invented a four-week programme and a change in frequency. |
| Hinglish | Kept the refusal and Saturday action in the response field. | Changed sleeping fine into an improvement last week. |
| Pending decision | Put a quotation about no booking in the plan. | Misclassified the therapist's words as client response. |

After these runs we replayed the saved synthetic statements and their references through the added wording checks. The checks withheld the invented duration, the unconfirmed Friday agreement, the unsupported sleep improvement and several other suspect claims. They also withheld a correct paraphrase of the walking correction. Review the exact source when this happens. The rules cannot verify meaning or causal claims, catch all errors or cover every language. For example, the unsupported link between stress and Tuesday survived. Changes in prompts, runtimes and model weights require retesting.

### Additional cases

We wrote four more fictional cases after the original checks. Qwen3 4B retained the in-person plan after the client changed their mind. It interpreted initial uncertainty as agreement and later withdrawal. The 2B model actually said the withdrawn task had been assigned. In the Marathi and English case, Qwen3 retained a persistent headache, but omitted wanting to discuss rest. Qwen3.5 2B changed a headache to abdominal pain and invented a sleep improvement. Both models needed corrections for speaker or field placement.

The Hindi case described a family member. Qwen3 4B kept the relationship but changed the meaning of the client's statement about themself. This led to a further change after the run. We now check both the original source and generated sentence for a few additional phrases about harm. Matching lines use the original wording. This literal rule misses other phrasings and languages. The extra cases are now regression examples.

Qwen3.5 4B was tested after that change. It used the Hindi source quotation, kept the revised tutor plan and preserved the headache and wish to discuss rest. It still misplaced timing in the Marathi note and incorrectly implied the client ended a discussion. With only four additional examples and a revised quotation rule, these results are descriptive. They cannot rank model accuracy.

### Speech

[Whisper Small](https://huggingface.co/Systran/faster-whisper-small) and [Large v3 Turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo) ran through faster-whisper with CPU int8, four threads, batch size two and English selected. The input was a synthetic Indian-English role play read twice with a one-second pause, 179.8 seconds total. This crosses the 150-second speech block boundary. The last appointment exchange was retained. Timings include model loading. RSS is the Python speech test process, measured separately from note generation.

| Speech model | Elapsed | Peak RSS |
|---|---:|---:|
| Small | 35.7 s | 900 MiB |
| Turbo | 92.1 s | 1,086 MiB |

Both returned the same 502 normalised words as the script except for “practiced” in place of “practised” on each reading. We ignored case, punctuation and timestamps. This clean repeated example cannot predict real conversations. In a separate browser test, Turbo took 14.6 s after stopping a short simulated Hindi dictation. The weekdays survived but some wording was off. The edited Hindi plan appeared in both the DAP text and reopened Word file. See [the earlier speech comparison and limitations](REVIEW.md).

For a longer test we repeated the same 89.4-second role play 30 times, inserting five seconds of silence after each copy. The 47 min 12 s mono WAV (119 MiB) went through the Flask transcription route with Whisper Small and English selected. It took 238.8 s in 20 decoded blocks. The in-process test, including the input buffer and Flask test client, peaked at 1,406 MiB RSS. We counted 30 occurrences each of the opening and closing phrases. The final closing line was timestamped 47:03. This checks that the decoder reached the end. It does not establish word accuracy, speaker separation, memory use in a real browser or end-to-end drafting time.

The real browser tests also cancelled a running 2B draft, confirmed that the model lock was released and started Qwen3 4B on the same fictional session. That second draft took 37.4 s including model startup. The clinician's observation, assessment and edited plan were retained in the reopened SOAP file. Source checks highlighted the missing phone commitment.

### Combined long-recording failure

A separate 31 min 28 s run used 20 repetitions of the synthetic role play and five-second gaps through the streaming Flask routes. Whisper Small finished in 218.6 s and produced 546 timestamped lines. All 20 closing phrases were present. Qwen3 4B reached the five-minute response timeout on the first excerpt. At 530.9 s elapsed overall there was **no generated note**. The note process peaked at 3,433 MiB. The speech process peaked at 1,500 MiB. These measurements are separate. The repeated input is artificial and the machine was shared.

A second experiment limited the first excerpt of a repeated synthetic transcript to 1,400 input tokens (65 lines). We stopped it after more than 160 seconds without a result. We kept the original excerpt size. The preview warns before drafting long text and allows switching to manual writing while the model runs. The shorter input experiment did not establish a fix.

For a time-sensitive appointment, use Quick note, a short summary or the manual editor alongside the transcript. Test a representative full-length fictional visit on the intended laptop before relying on any automated drafting workflow.
