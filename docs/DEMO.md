# Demo script · approximately 2 minutes 30 seconds

Start on Northline at desktop width with the default booking. Use the synthetic demo without provider credentials. Keep the highlighted evidence, chart and review dialog in frame.

## 0:00–0:20 · The problem

“Maya’s manager has a twelve-thousand-dollar Reel ready to go. The fee works. The date works. But a ninety-day exclusivity request could break another deal. Before replying, we need to know exactly what we can offer and what we must keep private.”

## 0:20–0:45 · Show the source

Click **Deal X-ray**, **at least 30 days**, then **Conflict map** and **Verify signed record**.

“These are fictional messages with saved annotations. Northline explicitly allows a shorter term. Maya privately asks us to check her other campaign. The signed record shows Fieldwork on February fifteenth. Each link takes me to the words behind the decision.”

## 0:45–1:05 · Prove the counter

Expand **Why 45 days?**

“January first is day one. February fourteenth is day forty-five. One extra day would block the signed post. Countermove finds every permitted duration, then recommends the one closest to what Northline asked for. We keep the fee and launch unchanged.”

## 1:05–1:25 · Protect the creator

Open **Review draft** and choose **Warm**. Show the disabled copy control. Review the wording, check approval and close without copying.

“The reply contains the revised terms. Fieldwork’s name, fee and Maya’s private note stay out. The app requires my approval before copying. It cannot send a message or sign a deal.”

## 1:25–1:55 · Change the facts

Open **Test scenario**. Choose **Feb 10**, **Jan 31**, then **Jan 30**.

“Move the booking forward five days. The counter drops to forty and my approval disappears. Here we can just meet the thirty-day minimum. One day earlier, only twenty-nine days remain. The draft is withdrawn. The next step is to reopen the terms or decline.”

## 1:55–2:15 · Replay the negotiation

Select **Reset demo**, **Replay**, then **Legal update**.

“Now suppose legal makes all ninety days mandatory. The earlier flexibility is marked as replaced. The same solver catches the conflict without moving a signed commitment or recycling our old answer.”

## 2:15–2:35 · Show a fresh case

Choose **Try Your Own Deal** and **Analyze locally**.

“This editable skincare offer produces a different answer, thirty-eight days. Here we used local rules. With credentials and explicit approval, a model can read less structured messages. The same evidence checks and decision rules still apply. Next we want to validate against the organizer’s starter threads.”

## Earlier recorded walkthrough

The private local recording (excluded from Git) runs 2 minutes 20.5 seconds. It uses the same Northline decision, boundaries and legal update as the offline talk above. The ending switches to Forma’s dated promise and then loads the real saved Codex review. The timestamp and duration describe the original CLI run. This is an edited sequence of Chrome captures with synthetic narration. The [chapter script](../web/demo/chapters.json) contains the exact spoken words.

To reproduce on macOS, install Chrome, build and run Countermove and ensure a validated Maya review already exists. The capture script aborts external requests and live model calls. It stops if the saved review is unavailable. The render command replaces the local MP4.

```sh
engine/.venv/bin/python -m pip install imageio-ffmpeg
python3 web/demo/voice.py
node web/demo/capture.mjs
engine/.venv/bin/python web/demo/render.py
```
