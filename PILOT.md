# Therapy Notes · First session

Use a fictional conversation first. This tool drafts text. The therapist remains responsible for the record and all clinical decisions.

## First run

1. Unzip the folder on a private, clinic-approved computer outside cloud-synced folders. Use Python 3.12. On Mac you can also use uv.
2. Run **Setup Therapy Notes** once while online. Choose the .command file on Mac or .bat on Windows. Leave the window open until it reports that setup finished. Select Standard for speech and both 4-bit note models (about 7.3 GB), Compact for the smallest speech model, Dictation for speech alone or Writing for typed notes. Downloads vary from just Python packages to several gigabytes. On a prepared computer, skip this step.
3. Run **Start Therapy Notes**. Keep the terminal window open. In the browser, look for **Local workspace**. The website marked **Public demo** accepts only a fictional sample.
4. With a note model installed, select **Use sample transcript**, choose a model under **Draft with** and select **Draft note**. The client declined the diary and agreed to put the phone away. Check whether the draft kept both details. If the plan is withheld, read the highlighted words and write the agreed action yourself in an editable session. Clear the sample. Try again with a fictional recording and export. Check the result in Word.

## After a visit, when you already know what to write

1. Confirm consent under your practice’s procedures and choose **Start a quick note**. No recording of the session is needed. Choose a format. Switching between progress, SOAP and DAP reorganises the same words.
2. Fill the relevant sections. Use **Jump to section** to skip empty fields. With a speech model installed, open **Dictation language and model** to set the spoken language. Choose **Dictate** beside a section, speak for up to 90 seconds, stop and correct the transcription. **Add to note** appends the text. **Cancel** leaves the field unchanged.
3. Add the date and reference if needed. Leave unnecessary details out. Use **Go to export**, check the note and follow the final review step below.

Full-recording drafts can time out on basic laptops. If you have only a few minutes, use **Start a quick note** or **Enter text** with a short summary. The [CPU test report](BENCHMARK.md) includes a 31-minute recording where transcription finished but drafting timed out.

## During a session

- Follow your clinic’s consent, record keeping and privacy procedures. Explain recording, local AI use, who can see the note and what you will keep. If consent is missing, use your normal non-recording workflow. A checkbox does not document the conversation.
- Use a private browser profile with extensions, sync, cloud spelling and translation services disabled. Check the microphone with fictional speech before the appointment.
- Choose **Record**, **Upload** or **Enter text**. For text, you can type a brief summary after the session. Use speaker labels such as `Client:` and `Therapist:`.
- For recording, pick a language or use automatic detection. Start with Whisper Large v3 Turbo. Check that the input meter moves when you speak. Optional background transcription processes speech in sections on the same computer. Keep the tab open and device awake. Use **Mark moment** to flag something you want to hear again. After stopping, select its time to replay from about five seconds earlier. Pause leaves the microphone connected. Stop ends recording. If consent is withdrawn, stop and clear the session. Local processing already in progress may finish.
- Select **Transcribe audio** after stopping. The recording remains available for replay in the tab. If the session is interrupted, unsaved work may be lost. There is no autosave.

## Before you file anything

1. Listen back where needed. Correct speaker identity, names, negations, dates and mixed languages. The app cannot tell who is speaking. Click a line and choose Client or Therapist to label it. Several lines may share the same approximate timestamp. If the draft labels a speaker who cannot be verified, the app may show an exact quotation instead.
2. Choose **Draft note** or **Write manually**. For a draft, start with Qwen 3.5 4B or choose Nanbeige 4.3 3B under **Draft with**. Use one at a time. Check timing and mixed-language details with either model. If the app offers a graphics processor, you can check the box to try it for this draft only. Leaving it unchecked uses the computer’s CPU. While drafting, you can type into any section. Choose **Finish manually** if you want to stop waiting. Any existing wording will stay and needs checking. Only you can write **Therapist observations** and **Therapist assessment**. The note model never receives these fields.
3. Read the whole transcript and check the draft against the session. Open each source and use playback. Check uncited lines too. Highlighted lines suggest possible changes or actions to verify. Select transcript words to add an exact quote to a section, or use **Add as quote** under a highlighted line. Check identifiers and attribution. **Edit transcript** lets you make corrections. A new draft updates only untouched sections. Edits and deletions are kept. **Return to note** keeps earlier wording and removes old source links if the transcript changed. A citation can be wrong, and a cited line may contain details the draft missed.
4. Check refusals, agreed actions, progress, safety discussions and who said what about whom. Remove unsupported statements, unnecessary identifiers and irrelevant quotations. Empty sections prove nothing. Add your own assessment as appropriate. Check how your practice groups each field before using SOAP or DAP.
5. Confirm review and download, or choose **View plain text**. Copy only if your practice permits it and clipboard history and sync are off. Verify the client reference, date and wording in the saved record. The file is unencrypted. Save it only to approved private storage. Clear the workspace before another client and close the terminal when finished. Clearing does not delete original files or downloads.

If the app fails, keep the tab open. If drafting fails, keep writing in the editor or select **Edit transcript** to retry. From the start, you can use **Start a quick note**. Do not paste session content into a cloud service to troubleshoot. Record only non-identifying details when reporting a problem.
