# Voice-over

Everything works offline. The microphone is on only while you record or test the level. The first use asks for your permission. AI agents can edit recordings, but there is no agent tool that starts the microphone.

## The recording bar
The row above the tracks is enough for narration. The microphone button in the toolbar shows or hides it.

| Control | Meaning |
|---|---|
| Record, pause, time | The same as F9 and Shift+F9 |
| Level | Moves while the microphone is on. **Too loud** appears when sound was cut off. Click it to clear it. |
| Microphone | Choose it before you record. During a recording the program asks: stop and keep it, pause and go on with the new one, or keep the present one. |
| Gain | Added by HoshiFrame after the microphone. The level of the microphone itself belongs to Windows: gear → *Windows microphone level*. |
| Test | Shows your level for up to a minute. Nothing is saved. |
| View | See below |
| Gear | Countdown, playback, headphones and all other settings |

**View while recording**
- **Fit entire timeline:** everything stays visible. The view zooms out gently as the recording grows.
- **Follow playhead:** keeps your zoom and scrolls along. A timeline that is completely visible at the start stays completely visible.
- **Fixed view:** nothing moves by itself.

You can zoom and scroll at any time. Your view then stays. When you scroll back to the playhead, it is followed again. Zooming never changes the sound or its place.

In a very low timeline the bar appears only while the microphone is on.

## Record with the workspace
1. Open the workspace **Voice-over** (list at the top right, or Sound → *Voice-over workspace*).
2. **Microphone** tab: choose the microphone. Press **Test level** and speak normally. The bar should reach the yellow part. The box beside it turns red when it was too loud.
3. Put on headphones. With loudspeakers, tick **Without its sound**, so the movie is not recorded a second time.
4. Move the playhead to the place where the voice begins. Click the **microphone button of an audio track**, or press **Record** or **F9**.
5. After the countdown the timeline plays and you speak. The recording grows on the track.
6. Press **Stop**, **F9** or the space bar. The recording is now an ordinary clip.

| Key | Action |
|---|---|
| F9 | Record, stop |
| Shift+F9 | Pause, resume |
| Ctrl+F9 | Record again from the same place |
| Ctrl+Shift+F9 | Cancel |
| Shift+Space | Scroll the script, pause it |

All keys can be changed in Edit → Keyboard shortcuts.

- **Nothing is covered.** When a track already has sound at this place, the recording goes to another audio track and the program says so.
- **Pause** turns the microphone off. Resume continues without a gap.
- **Retake** replaces the selected recording and keeps its sound settings. Undo brings the earlier take back.
- **Cancel** moves an unfinished recording to the recycle bin.
- While you record, the timeline cannot be changed, also not by agents.

## Script
Paste the text in **Write**, or import a TXT, MD or DOCX file. An empty line starts a new section. **Read** shows it large. Set size and words per minute. The text moves together with the recording, and the mouse wheel moves it by hand. Click a section and press **Record section** to record only this one. The next one is then ready. A recorded section is replaced at its own place. The script is saved in the project.

## Voice sound
Select a recording and open **Voice sound**. Start with the preset *Movie review*. It listens to the pauses and adjusts noise reduction and noise gate to your room. Then press **Set voice level**. Every value can be changed later, and the recorded file stays as it is.

**Lower other sound while the voice speaks** makes the movie quieter during narration. It is a live rule: when you move or cut the voice, it follows. *Voice is louder than* decides what counts as speech.

## Strip Silence
Cuts the pauses out of narration. Every part of the speech becomes its own clip, and the recorded file does not change.
1. Select one or more clips with sound. Right-click and choose **Strip Silence…**, or use the menu Sound.
2. Red marks on the waveform show what will be cut. The panel shows the number of silent sections and the length before and after.
3. Start with the preset **Movie Review**. Change a value, and the red marks follow at once.
4. Press **Apply**. One undo brings everything back.

| Setting | Meaning |
|---|---|
| Silence is below | Automatic measures the background and the voice of every clip. Switch it off to set a level. Lower it when quiet words turn red. |
| Shortest pause | Shorter pauses stay. |
| Shortest speech | Shorter sounds between two pauses, like a click, are cut too. |
| Keep before, after speech | Room for breaths and the ends of words. |
| Short fades at the cuts | Prevents clicks. |
| Close gaps | On: the parts of a clip move together. Off: every part stays at its original time, for a voice that must fit the picture. |
| Also move later clips on this track | Off: only the selected clips move. Video and other tracks never move. |

A clip that is linked to a picture is cut together with it. Unlink it first if the picture must stay. Clips with changed speed are left out.

## Volume of a clip
Every sound clip has a yellow line. Its height is the volume.
- **Drag it up or down.** The value in dB is shown beside the mouse. Hold **Shift** for fine steps. The lowest place is silence, the highest +24 dB.
- **Several clips:** select them and drag one line. All change by the same number of dB.
- **Keyframes:** Alt+click the line. Drag a point up, down or sideways. Drag the line between points to move all of them. Right-click a point to delete it.
- **Exact value:** Properties → Audio → Volume. Type −6, +3.5 or Mute. **Reset** returns to 0 dB.
- Right-click the clip → **Volume** for reset, louder or quieter by a number, mute, and *Lower until nothing is too loud*.

A red edge below the waveform marks places where this clip alone would distort. Sound effects and other tracks are not part of this measurement, so watch the meters too. To move a clip, drag it beside the line or drag sideways.

The volume of the clip, the volume of the track and the recording gain are three separate controls.

## Waveform
The waveform follows the volume of the clip. Right-click a track header to switch that off, or to hide the volume line. The height is in decibels, so quiet speech is visible: the middle is −60 dB, the edge is 0 dB. Right-click a track header to switch **Waveforms in decibels** off. Drag the lower edge of the header to make a track taller. A tall track shows left and right separately.

## Files
Recordings are WAV files, normally 48 kHz, 24 bit, mono, in the folder *Recordings* beside the project. Half an hour needs about 260 MB. Undo and effects never delete or change them. One recording can last three hours.

## When something goes wrong
| What you see | What to do |
|---|---|
| Windows does not allow the microphone | *Microphone privacy* in the Microphone tab opens the right page. Allow microphone access and desktop apps. |
| Only complete silence arrives | The microphone is muted at the headset or in Windows. |
| No microphone was found | Connect it and press **Refresh**. |
| The microphone stopped sending sound | It was unplugged. Everything until then is on the timeline. |
| The voice is late or early | The delay reported by the devices is corrected already. Enter the rest under *Delay correction*. Bluetooth headsets often need this. |
| The program or computer stopped during a recording | Open the project again. It offers the interrupted recording. |
| The drive is almost full | Recording ends at 100 MB of free space and keeps everything. |
