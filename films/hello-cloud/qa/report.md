# QA: hello-cloud-draft.mp4

1920x1080 @ 15.000 fps, 10.00 s, audio: True

| level | check | detail |
|---|---|---|
| PASS | render vs plan | 1920x1080, 15 fps, 10 s |
| PASS | frame 0 | mean 174.0, contrast 54.7; still confirm it's a finished composition |
| PASS | hook text | 'Made in the cloud' at 0.1 s: ~134.7 px font (>= 84), contrast 12.1:1 (>= 7:1) |
| PASS | term text | 'Rendered on GitHub Actions' at 6.3 s: ~76.4 px font (>= 48), contrast 12.0:1 (>= 7:1) |
| PASS | single-frame flashes | none |
| PASS | pops | none |
| INFO | detected cuts | [] |
| WARN | frozen stretch | 0.6-2.87 s (2.27 s): designed hold or dead air? |
| WARN | frozen stretch | 2.93-5.73 s (2.8 s): designed hold or dead air? |
| WARN | frozen stretch | 6.8-10.0 s (3.2 s): final hold |
| PASS | loudness | -13.7 LUFS (target -14.0 +/-1), true peak -1.5 dBTP (<= -1.0) |
| INFO | loudest moment | loudest 100 ms at 1.1 s (-6.1 dBFS); voice clock: confirm the payoff hit is the loudest non-voice sound and sits in a VO pause |
| PASS | silence before peak | silences >= 0.4 s below -30.0 dBFS: [{'from': 0.0, 'to': 0.95}, {'from': 2.0, 'to': 3.2}, {'from': 5.85, 'to': 9.95}] |

Sheets: films/hello-cloud/qa/beats_sheet.jpg, films/hello-cloud/qa/phone_sheet.jpg, films/hello-cloud/qa/hook_sheet.jpg
Look at all three: numbers catch broken, not bad. The hook sheet is the muted test.
