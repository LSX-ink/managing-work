"""Alfred's communication skills library: the data. comms_skills.py turns it into about 1,000 named skills.

Each skill is a short, real method Alfred follows (steps, a shape to copy, what to avoid). Alfred applies it himself
with whichever AI is answering (OmniRoute's free AIs first, Claude as the backup), so no skill costs an extra call.
Lines are "Name | how to do it". Keep the guidance short enough to read out loud.
"""

# ---- 1. Messages to write: purpose x channel ------------------------------------------------------------------
# Every purpose works on every channel below, so "thank-you note by text" and "thank-you note by email" are both skills.
PURPOSES = """
Thank-you note | Say exactly what they did, what difference it made, then a warm close. No "but" and no request.
Apology | Own it in the first line ("I'm sorry I..."), say the impact on them, what you've fixed, what changes next. No "if" or "but".
Follow-up | Remind them of the last contact in one line, add something new or useful, end with one easy question.
Polite chaser | Assume they're busy, restate the one thing you need and the date, offer to make it easier.
Second chaser | Shorter than the first, give a clear option to say no ("If now isn't right, just say and I'll close this off").
Final chaser | Friendly closing-the-loop note: you'll stop following up, door stays open, one line on how to reach you.
Introduction of yourself | Who you are in one line, why you're contacting them specifically, one clear ask, easy way to reply.
Introducing two people | Say why each should meet the other, one line on each, then step back ("I'll let you two take it from here").
Request for help | Say what you need, why them, how long it takes, and make no feel easy to say.
Request for a favour | Small, specific ask, a deadline if there is one, and thank them whatever they decide.
Saying no | Thank them, a clear no in the first two lines, a short honest reason (optional), an alternative if you have one.
Declining an invitation | Thanks for thinking of you, can't make it, wish it goes well, suggest another time if you mean it.
Accepting an invitation | Yes plus the details back (date, time, place), what you'll bring, and that you're looking forward to it.
Invitation | What, when, where, who it's for, how to reply and by when. Put the date first.
Meeting request | Purpose in one line, two or three time options, how long, and where or the call link.
Rescheduling | Apologise briefly, give the reason in a few words, offer two new times, thank them for being flexible.
Cancelling | Say it early and plainly, a short reason, apologise for the change, offer a new date or next step.
Reminder | Friendly nudge with the key detail first (date, time, place) and what they need to bring or do.
Confirmation | Repeat back the agreed details as a short list so both sides have the same record.
Status update | Where it's at, what's done, what's next, any blocker and the date. Good news first.
Bad news | Say it early and plainly, give the reason, show you understand the impact, then the plan or options.
Delay notice | Say it before the deadline, the new date, why, and what you're doing so it doesn't happen again.
Price increase notice | Give notice early, the new price and date, one honest reason, what stays the same, thank them.
Payment reminder | Invoice number, amount, due date, how to pay. Polite and factual, no blame.
Overdue payment | Days overdue, amount, how to pay, a clear new date, and the next step if it's missed. Calm, never threatening.
Complaint | What happened, when, the effect, what you want done, by when. Facts not feelings, polite but firm.
Reply to a complaint | Thank them, say sorry for the experience, show you understand, say what you'll do and when.
Reply to praise | Thank them by name, mention the detail they liked, say what it means to you, invite them back.
Congratulations | Name the achievement, say why it's impressive, wish them well for what's next.
Condolences | Short and sincere: "I'm so sorry about...", a kind memory if you have one, a specific offer of help, no fixing.
Get well soon | Warm wish, no pressure to reply, one specific offer of help.
Checking in on someone | Say you thought of them, ask an open question, make it fine for them not to reply.
Welcome message | Warm welcome, what happens next, who to ask, one useful tip.
Goodbye or leaving message | Thanks for specific things, a good memory, how to stay in touch.
Handover note | What's done, what's in progress, what's due when, where things are, who to ask.
Feedback to someone | One specific thing that went well, one specific thing to change and why, an offer to help.
Asking for feedback | Say what you want feedback on, ask two or three specific questions, give a deadline, thank them.
Asking for a review | Thank them for choosing you, one-tap link, say it takes a minute and helps a small business.
Sales enquiry reply | Thank them, answer their exact question first, one line on why you, a clear next step.
Quote or proposal cover note | What you'll do, the price, how long, what's included, how to say yes.
Cold outreach | One line about them, one specific problem you can fix, a tiny proof, a yes-or-no question. No link in the first message.
Warm-up message | Comment on something real they posted or did, no pitch, no link.
Re-engagement | It's been a while, one useful thing that's new, a low-effort question to restart.
Referral request | Thank them, say who you help best, ask if anyone comes to mind, make it easy to pass on.
Networking message | Where you met or what you share, one genuine compliment or question, a small ask like a 15-minute chat.
Asking for a raise | Facts first: results, extra responsibility, market rate. Ask for a meeting, not the money, in writing.
Resignation | Clear notice date in the first line, thanks, offer to help with the handover. Keep it short and positive.
Job application cover note | Why this role, two proofs that match their needs, one line on why you'd enjoy it, ask for a chat.
Thank-you after an interview | Thanks within 24 hours, one thing you enjoyed discussing, why you're a fit, looking forward.
Out-of-office | Dates away, when you're back, who to contact if urgent, and that you'll reply on return.
Setting a boundary | Kind but clear: what you can do, what you can't, from when. No long explanation needed.
Making up after an argument | Your part first, what you understand about how they felt, what you'd like to do differently.
Asking for an extension | Ask before the deadline, a new date, the honest reason, what's already done.
Escalation | What happened, what you tried, why it needs them, what you need decided and by when.
Announcement | The news in the first line, what it means for them, what they need to do, who to ask.
Event recap | What happened, highlights, thanks, what's next.
Customer onboarding | Welcome, the first three steps, what you need from them, when you'll check in.
Order or booking update | The status, the date, any action needed, how to contact you.
Refund or returns reply | Say sorry, confirm what you'll refund and when, any steps for them, thank them.
Small talk opener by message | Light, specific question about something they shared, nothing heavy.
""".strip()

CHANNELS = """
Email | Subject line that says the point; greeting; short paragraphs; one ask; sign-off. Up to about 150 words.
Text message | Under 300 characters, first name greeting, no sign-off needed, one clear ask.
WhatsApp | Friendly, short lines, at most one emoji if it fits, voice-note-free, one ask.
Instagram DM | Under 250 characters for a first message, a question, no link and no prices in the first DM.
LinkedIn message | Professional but human, under 100 words, mention the shared link (group, post, company).
Letter | Address, date, formal greeting, clear paragraphs, "Yours sincerely" (named) or "Yours faithfully" (unnamed).
Voicemail script | Name and reason in the first 5 seconds, one ask, number said twice slowly, under 30 seconds.
Slack or Teams message | Lead with the ask or answer, bullets for details, tag only who needs it, thread replies.
""".strip()

# ---- 2. Tone changers -------------------------------------------------------------------------------------------
TONES = """
Warmer | Add a kind opener, use their name, swap cold words ("per", "kindly note") for everyday ones.
Firmer | Remove "just", "sorry to bother", "maybe"; state the need and date plainly; stay polite.
More formal | Full sentences, no slang or contractions, "Dear" and "Kind regards".
More casual | Contractions, shorter sentences, "Hi" and "Thanks", like talking to a friend.
Shorter | Keep the ask and the one key fact, cut the rest; aim for half the length.
Plainer English | Short everyday words, one idea per sentence, no jargon.
More confident | Remove hedges ("I think", "hopefully", "just"), use active verbs, say what will happen.
Less pushy | Swap demands for options, add "no pressure", make no an easy answer.
Diplomatic | Name the shared goal, use "we", describe the issue not the person, suggest a way forward.
More apologetic | Own the mistake clearly once, show you understand the impact; don't grovel.
More enthusiastic | Lead with what you're excited about, energetic verbs, one exclamation mark at most.
Neutral | Remove emotion words, stick to facts, dates and next steps.
Professional | Clear structure, polite, no slang, proper greeting and sign-off.
Friendly | Warm greeting, light personal touch, positive close.
British polite | Soften asks ("Would you mind...", "When you get a chance..."), understate, thank twice.
More direct | Put the point in the first sentence, cut the build-up.
More persuasive | Lead with their benefit, add one proof, end with a clear easy next step.
More empathetic | Name what they're feeling, show you understand before you explain.
Upbeat | Positive framing: what's possible, not what's wrong.
Calmer | Lower the heat: no capitals, no exclamation marks, facts, a steady next step.
More humble | Credit others, swap "I" boasts for results and thanks.
Assertive | State your view and need clearly and respectfully, no apology for having a need.
Playful | Light humour, a fun line at the start or end, still clear on the point.
More sincere | Specific details instead of stock phrases; mean every line.
More detailed | Add the who, what, when, where and why the reader will need.
More grateful | Thank them for specific things, early and at the end.
Urgent but polite | Say the deadline and why it matters up front, thank them for the quick help.
Reassuring | Say what's under control, what happens next, and that you're on it.
Respectful to a senior | Get to the point fast, give options with your recommendation, ask for a decision.
Kind to a junior | Encouraging, explain the why, offer help, no talking down.
Customer-friendly | Their benefit first, no internal jargon, clear next step, thank them.
Less defensive | Remove "as I said", "actually", "to be fair"; acknowledge their point first.
Less passive-aggressive | Remove "per my last email", "as previously mentioned"; just restate kindly.
Gender-neutral | Use "they", "everyone", "team" instead of "guys" or he/she guesses.
Inclusive | Avoid idioms some readers won't get, avoid assumptions about age, family or background.
For a child | Very short sentences, simple words, kind and encouraging.
For an older reader | Clear and respectful, no slang or abbreviations, bigger chunks of explanation.
For a non-native speaker | Simple grammar, no idioms or phrasal verbs, one idea per sentence.
Executive summary style | One-line bottom line, three bullets, decision needed.
Storytelling | Start with a moment, a problem, what changed, the result.
""".strip()

# ---- 3. Translation ---------------------------------------------------------------------------------------------
# (language, the formality note Alfred keeps in mind)
LANGUAGES = """
French | Use "vous" for business and strangers, "tu" for friends.
Spanish | "Usted" for formal, "tú" for friends; Latin American Spanish uses "ustedes" for all plurals.
German | "Sie" for business, "du" for friends; capitalise nouns.
Italian | "Lei" for formal, "tu" for friends.
Portuguese (Portugal) | "O senhor/a senhora" or "você" with care; "tu" is common for friends.
Portuguese (Brazil) | "Você" is normal; "o senhor/a senhora" for very formal.
Dutch | "U" for formal, "je/jij" for most everyday messages.
Polish | "Pan/Pani" for formal; first names for friends.
Romanian | "Dumneavoastră" for formal, "tu" for friends.
Greek | Use the plural "εσείς" for formal.
Swedish | "Du" is normal for almost everyone.
Norwegian | "Du" is normal for almost everyone.
Danish | "Du" is normal for almost everyone.
Finnish | "Te" for very formal, "sinä" for most messages.
Czech | "Vy" for formal, "ty" for friends.
Hungarian | "Ön/Maga" for formal, "te" for friends.
Turkish | "Siz" for formal, "sen" for friends.
Russian | "Вы" (capital) for formal, "ты" for friends.
Ukrainian | "Ви" for formal, "ти" for friends.
Arabic | Modern Standard Arabic for writing; formal greetings like "السلام عليكم".
Hebrew | Mostly informal; mind masculine/feminine verb forms.
Farsi | Use polite plural "شما" for formal.
Urdu | "Aap" for formal and elders, "tum" for friends.
Hindi | "Aap" for formal and elders, "tum" for friends.
Punjabi | "Tusi" for formal and elders.
Bengali | "Apni" for formal, "tumi" for friends.
Tamil | Use respectful "neenga" for formal.
Gujarati | "Tame" for formal.
Chinese (Simplified) | "您" for formal, "你" for friends; Mainland China.
Chinese (Traditional) | "您" for formal; Taiwan and Hong Kong.
Cantonese | Spoken style for chats, written Chinese for formal.
Japanese | Use です/ます polite form for business; add "様" to names.
Korean | Use 합니다/해요 polite endings for business; "님" after names.
Vietnamese | Pick the right pronoun for age (anh/chị/em); "quý khách" for customers.
Thai | End with "ครับ" (male speaker) or "ค่ะ" (female speaker) to be polite.
Indonesian | "Bapak/Ibu" for formal; "kamu" for friends.
Malay | "Encik/Puan" for formal.
Filipino (Tagalog) | Add "po" and "opo" for respect.
Swahili | Greetings matter: start with "Habari" and ask after them.
Zulu | Use respectful plural greetings "Sawubona" to one person, "Sanibonani" to many.
Xhosa | "Molo" to one, "Molweni" to many; respect for elders.
Afrikaans | "U" for formal, "jy" for friends.
Sesotho | "Lumela" to one, "Lumelang" to many; "ntate/mme" for respect.
Setswana | "Dumela rra/mma" for respect.
Yoruba | Respectful plural "ẹ" for elders.
Igbo | Polite greetings to elders first.
Hausa | Greet before business; "Malam/Malama" for respect.
Amharic | Formal "እርስዎ" for elders and strangers.
Somali | Greet with "Asalaamu calaykum" in formal messages.
Welsh | "Chi" for formal, "ti" for friends.
Irish | Short formal greetings like "A chara" in letters.
Scottish Gaelic | "Sibh" for formal, "thu" for friends.
Croatian | "Vi" (capital) for formal.
Serbian | "Vi" for formal; Cyrillic or Latin script, ask which.
Bulgarian | "Вие" for formal.
Slovak | "Vy" for formal.
Lithuanian | "Jūs" for formal.
Latvian | "Jūs" for formal.
Estonian | "Teie" for formal.
Albanian | "Ju" for formal.
""".strip()

# ---- 4. Conversation skills (talking and listening) -------------------------------------------------------------
CONVERSATION = """
Active listening | Look at them, don't plan your answer, nod, then play back what you heard before you respond.
Reflecting back | Repeat their key words: "So the deadline's the worry?" It shows you heard and lets them correct you.
Paraphrasing | Say their point in your own words, then check: "Have I got that right?"
Summarising a conversation | Before you finish, list what was agreed, who does what, and by when.
Open questions | Start with what, how or tell me about, so the answer can't be just yes or no.
Follow-up questions | Pick one detail from their answer and ask about it: "What made you choose that?"
Clarifying questions | "When you say soon, what date are you thinking?" Turn vague words into specifics.
Labelling emotions | "It sounds like that was really frustrating." Name the feeling, then pause.
Validating feelings | "That makes sense, anyone would feel that." You can agree with the feeling without agreeing with the facts.
Comfortable silence | After a question, count to five before speaking. People often fill the gap with the real answer.
Not interrupting | Wait for a full stop and a breath. If you jump in by accident, say "Sorry, go on."
Small talk openers | Comment on the shared moment (place, event, weather), then ask an open question about them.
Keeping a conversation going | Use their answer as your next question; share a small related bit about you; repeat.
Ending a conversation politely | Signal ("I'll let you get on"), sum up one nice thing, say goodbye with a reason to meet again.
Remembering names | Repeat the name straight away ("Nice to meet you, Sam"), use it once more, link it to something.
Introducing yourself | Name, one line on what you do, one line that invites a question.
Elevator pitch | Who you help, the problem you fix, the result, in under 30 seconds. End with a question.
Telling a story | Set the scene in one line, the problem, what happened, the twist or lesson. Under two minutes.
Giving a compliment | Specific and about effort or choices: "The colours on your menu really pop."
Taking a compliment | Just "Thank you, that means a lot." Don't wave it away.
Giving bad news in person | Warn first ("I've got some difficult news"), say it plainly, stop, let them react, then talk next steps.
Saying no in person | "Thanks for asking. I can't this time." Keep it short; don't over-explain.
The broken record | Calmly repeat the same clear sentence when someone keeps pushing.
Fogging | Agree with any truth in criticism ("You might be right that I was late") without getting defensive.
Asking for what you want | Say it in one sentence with "I'd like...", then stop talking.
Saying sorry well | "I'm sorry I [what you did]. I can see it [impact]. Next time I'll [change]." No "but".
Accepting an apology | "Thank you for saying that." You can accept the apology without saying it was fine.
Giving feedback (SBI) | Situation, Behaviour, Impact: "In the meeting, when you cut in, the client lost their thread."
Receiving criticism | Breathe, thank them, ask for an example, say what you'll take away. Decide later if it's fair.
Constructive disagreement | "I see it differently, can I share why?" Argue the idea, never the person.
De-escalating anger | Lower your voice, slow down, acknowledge the feeling, ask what would help right now.
Calming a worried person | Listen fully, name the worry, give one fact that helps, agree a small next step.
Conflict resolution | Each side says their view without interruption, find the shared goal, list options, pick one together.
I-statements | "I feel X when Y happens because Z. Could we try...?" instead of "You always...".
Setting a boundary in person | "I'm not able to do that, but I can do this." Calm, kind, no long reasons.
Handling interruptions | "Hold that thought, let me finish this point and then I want to hear it."
Handling a know-it-all | Thank them for the point, bring it back to the goal, ask others for their view.
Talking to a shy person | Ask easy questions about things they like, share a bit first, don't fill every silence.
Talking to someone grieving | "I'm so sorry." Then listen. Use the person's name. Avoid "at least" and "everything happens for a reason".
Supporting a friend | Ask "Do you want advice or just to talk?" and respect the answer.
Encouraging someone | Point to a real strength you've seen, and to progress they've already made.
Motivating a team | Say why it matters, what good looks like, and recognise effort out loud.
Persuading with reasons | Their goal first, then your idea as a way to reach it, one proof, one easy step.
Negotiating basics | Know your walk-away point, let them name a number first, trade concessions, never give one for free.
Anchoring a price | Name a well-reasoned first number; later offers will be judged against it.
Win-win framing | "What would make this work for you?" Look for things cheap for you and valuable to them.
Asking for a discount | Ask politely with a reason (paying upfront, a longer deal, a referral) and let them answer.
Handling silence in negotiation | After your offer, stop talking. Let them speak first.
Making a request on the phone | Name, reason, the ask, then confirm details back. Have notes in front of you.
Phone manners | Smile as you speak, say who you are, use their name, sum up before you hang up.
Leaving a voicemail | Name, number, reason, number again, all under 30 seconds.
Video call presence | Camera at eye level, light in front, mute when not speaking, look at the lens for key points.
Running a meeting | Agenda, goal, timekeeper, decisions and actions written down before people leave.
Speaking up in meetings | Prepare one point beforehand, say it early, keep it under 30 seconds.
Building rapport | Find common ground, match their pace and energy, be curious about them.
Mirroring | Repeat the last two or three words they said as a question. It invites them to say more.
Reading body language | Look for clusters (crossed arms plus short answers), not single signs; check by asking.
Open body language | Uncrossed arms, facing them, relaxed shoulders, steady eye contact.
Eye contact | Hold for about 3-5 seconds, then look away naturally; more when listening than speaking.
Tone of voice | Lower and slower sounds calmer and more confident; vary pitch so you don't sound flat.
Speaking slowly | Pause at full stops; aim for about 140 words a minute.
Cutting filler words | Replace "um", "like" and "you know" with a short pause.
Pausing for effect | Pause before and after your key point so it lands.
Being concise | Point first, one reason, one example, stop.
BLUF (bottom line up front) | Say the conclusion first, then the detail if they want it.
PREP structure | Point, Reason, Example, Point again. Good for answering on the spot.
STAR answers | Situation, Task, Action, Result. For interview and "tell me about a time" questions.
What, so what, now what | What happened, why it matters, what we do next. For updates and reports.
Explaining simply | Use an everyday comparison, skip jargon, check understanding with "Does that make sense?"
Teaching someone a task | Show it, do it together, let them do it, give feedback.
Checking understanding | Ask them to say it back in their words instead of "Any questions?"
Asking good questions | One question at a time, short, open, and then listen to the whole answer.
Handling a question you can't answer | "Good question, I don't know yet. I'll find out and come back by Friday."
Buying thinking time | "Let me think about that for a second." Then pause. It's fine.
Responding to a rude comment | Stay calm, ask "What do you mean by that?" or move on. Don't match their tone.
Handling teasing | Smile and play along if it's friendly; say "I'm not loving that" if it isn't.
Stopping gossip | "I'd rather not talk about them when they're not here." Then change topic.
Changing the subject | Link to something said ("Speaking of holidays...") or be honest ("Can we talk about something else?").
Small talk at work | Weekend, plans, food, shows; avoid money, politics, religion and looks.
Talking to your boss | Bring solutions with problems, be brief, confirm decisions in writing.
Managing up | Learn how your boss likes updates (how often, how long) and give them that way.
Talking to clients | Their goal first, plain words, confirm what you'll do and when, then do it.
Talking to strangers | Shared situation, light comment, open question, read whether they want to chat.
Networking events | Join groups of three, not two; ask what brought them; swap details and follow up in 48 hours.
Making a good first impression | On time, smile, name, handshake or wave, one good question about them.
Assertiveness | Respect their needs and yours: clear, calm, honest, no apology for existing.
Saying what you mean | Swap hints for clear asks: "Can you send it by 3?" not "It'd be good to have it soonish."
Avoiding blame language | Describe what happened and what's next, not who's at fault.
Owning mistakes | "That was my mistake. Here's what I've done to fix it."
Showing appreciation | Say thanks for a specific thing, soon after, in front of others if they'd like that.
Celebrating others | Share their win publicly, say what it took, ask how they did it.
Empathy statements | "That sounds hard." "I can see why you'd feel that." "Thanks for telling me."
Asking how someone really is | "How are you, really?" Then wait. Mean it.
Listening without fixing | Hold back advice until they ask; say "That sounds tough, tell me more."
Talking about money | Pick a calm time, use numbers, focus on the shared plan, not blame.
Talking about feelings | Name it simply ("I felt left out"), own it, say what would help.
Hard conversations | Plan your opening line, say it early, listen more than you talk, agree one next step.
Breaking up kindly | In person if safe, clear and short, own your reasons, don't give false hope.
Talking to children | Get down to their eye level, short sentences, name feelings, offer two choices.
Talking to teenagers | Side-by-side chats (car, walks), listen more, ask about their world, no lectures.
Talking to elderly relatives | Patience, clear speech, ask about their stories, check hearing and pace.
Talking to someone with dementia | Short simple sentences, one question at a time, enter their reality, don't argue.
Cross-cultural communication | Learn greeting norms, avoid idioms, check understanding, don't assume directness means rudeness.
Communicating across language barriers | Simple words, slow pace, gestures, write key numbers down.
Giving instructions | Number the steps, one action per step, say why, check they've got it.
Giving directions | Landmarks over street names, left and right in order, repeat the last step.
Making announcements | The news first, then the why, then what people need to do.
Public speaking basics | Know your first and last lines by heart, three main points, pause, look at people.
Calming nerves before speaking | Slow breath out for longer than in, power posture for two minutes, practise your first line.
Opening a talk | A question, a surprising fact or a short story; never "Um, so I'm going to talk about".
Closing a talk | Sum up the three points, one call to action, a strong last line, then "Thank you".
Handling Q&A | Repeat the question, answer briefly, check "Does that answer it?", move on.
Presenting data | One message per slide, say what the number means, compare it to something familiar.
Toasts and speeches | Who you are, a short story about them, a kind wish, raise the glass. Under three minutes.
Pitching an idea | The problem, your idea, why it works, what you need, the next step.
Interview answers | Listen to the whole question, STAR structure, two minutes max, end with the result.
Asking questions in an interview | Ask about the team, what success looks like, and the next steps.
Salary conversation | Research the range, give a number at the top of it with reasons, then stay quiet.
Customer calls | Greet, name, listen, confirm the problem, solve or give a time, thank them.
Sales calls | Questions before pitch, listen 70%, sum up their need, show one fit, ask for the next step.
Discovery questions | "What's the biggest headache with...?" "What happens if nothing changes?" "What would great look like?"
Closing a sale | Sum up the need and fit, then ask "Shall we get started?" and wait.
Follow-through | Do what you said by when you said, then tell them it's done.
""".strip()

# ---- 5. Handling objections (sales and everyday) ----------------------------------------------------------------
OBJECTIONS = """
It's too expensive | Agree price matters, ask "Compared to what?", show the cost of doing nothing, offer the smaller plan.
I need to think about it | "Of course. What's the main thing you're weighing up?" Then answer that one thing.
Send me some information | Send one short page, and ask one question so you know what to put in it.
We already have a website | "Great. Is it bringing you enquiries?" Offer a free look at quick wins.
We already have someone | Respect it, ask what they'd change if they could, leave a door open.
Not right now | Ask when would be better, agree a date to check back, send something useful in between.
I'm too busy | "That's exactly why we do it for you." Offer the shortest next step (a two-line reply).
I don't see the value | Ask what results matter to them, link one feature to that result, give a real example.
I need to ask my partner or boss | Offer a short summary they can forward, ask what questions the other person might have.
Can you do it cheaper | Trade, don't cut: smaller scope, longer term, or payment upfront for a lower price.
I had a bad experience before | Ask what went wrong, show how you avoid that exact problem, offer a preview first.
How do I know you're legit | Share reviews, real examples, business address and the free preview with no payment first.
I can do it myself | "You can. The question is whether it's the best use of your time." Offer the done-for-you option.
We get enough customers already | Talk about better customers, fewer time-wasters, or charging more.
I don't trust online payments | Explain the secure payment provider, offer a deposit and pay-on-completion.
Your competitor is cheaper | Ask what's included in theirs, compare like for like, show the extra value.
I'm not interested | Thank them, ask "Is it timing or not a fit at all?", respect the answer and stop.
Just email me | Agree, ask the one thing to include so it's useful, confirm the email address.
The timing is wrong | Ask what's happening, offer to book a date later, give one tip that helps now.
We tried that and it didn't work | Ask what was tried, what happened, and what would be different now.
I don't have the budget | Ask about budget timing, offer a payment plan or smallest option, or check back later.
It's not a priority | Ask what is the priority, and link your offer to it if it honestly fits.
I'm happy with how things are | Ask what would make it even better, plant a seed, stay in touch.
Call me back later | Agree a specific day and time and put it in the calendar.
How long does it take | Give an honest range, the first visible step and when they see a preview.
What if I don't like it | Explain previews, revisions and cancel-any-time terms.
Are there hidden costs | List every cost clearly in writing; say what isn't included too.
I need to see more examples | Share two or three relevant examples close to their business.
Can I have a contract | Explain the terms clearly; if it's no-contract, say why that protects them.
I'll wait until next year | Ask what changes next year, and what waiting costs in lost enquiries.
Friend of a friend will do it | Wish them well, offer a free second opinion if they ever want one.
We're a small business | "So are we. That's who we build for." Show small-business pricing.
I don't use the internet much | Explain how customers search for them, offer to handle it all.
Customer says you're wrong | Thank them, check the facts calmly, correct with evidence or apologise if they're right.
Someone says "calm down" | Don't argue; slow your voice and say "I'm calm. I want to sort this."
Family member says "you always" | "It feels like always to you. Can we talk about the last time?"
Boss says no to your idea | Ask what would need to be true for a yes, offer a small trial.
Friend cancels again | Say how it lands for you, ask if something's going on, suggest a simpler plan.
Landlord ignores repairs | Put it in writing with dates and photos, a clear deadline, and the next step you'll take.
Customer wants a refund outside policy | Empathise, explain the policy, offer what you can (credit, partial refund, fix).
""".strip()

# ---- 6. Reading and understanding messages ----------------------------------------------------------------------
UNDERSTANDING = """
Summarise a message | Three bullets at most: what they want, by when, what you need to do.
One-line TL;DR | One sentence a busy person could read in five seconds.
Find the actual ask | Pull out the one thing they need from you, in their words.
Spot the deadline | Find every date or time and say which is the real deadline.
List action items | Who does what by when, as a checklist.
Read the tone | Say whether it sounds happy, neutral, annoyed or worried, and which words show it.
What they really mean | Explain any hints or polite code ("with respect" often means "I disagree").
Spot a scam | Look for urgency, payment requests, odd links, wrong sender address, passwords or codes asked for.
Spot red flags in a lead | No real business details, vague job, strange budget, pressure, asks to move off the platform.
Is a reply needed | Say yes or no and why, and how soon.
Priority check | Urgent and important, important not urgent, or can wait.
Questions to answer | List every question in the message so none get missed.
Compare two messages | What changed, what's new, what's missing.
Summarise a thread | The story so far, where it's at now, what's waiting on whom.
Meeting notes to actions | Turn notes into decisions, actions with owners, and open questions.
Pull out key facts | Names, numbers, dates, places and amounts as a list.
Explain jargon | Turn industry words into plain English.
Simplify a letter | Explain an official or legal letter in plain words: what it says and what to do.
Sentiment of reviews | Group reviews into what people love, what they don't, and quick wins.
Draft three reply options | Short, medium and detailed replies to pick from.
Find the decision needed | What needs deciding, the options, and a recommendation.
Check what I've missed | Compare my reply against their message and flag anything unanswered.
Spot assumptions | List what the message takes for granted that may not be true.
Fact or opinion | Mark each claim as fact (checkable) or opinion.
Translate and summarise | Translate a foreign-language message, then sum it up in English.
Find the emotion behind it | What might they be feeling, and what might help.
Who should reply | Say who's best placed to answer and why.
Thread catch-up for a call | Three bullets to know before the call, plus one question to ask.
Prep for a conversation | Their likely goals, your goal, three points, one question, and your walk-away.
Debrief a conversation | What went well, what didn't, what to do next time, and any follow-up to send.
""".strip()

# ---- 7. Work and business situations ----------------------------------------------------------------------------
WORKPLACE = """
Daily stand-up update | Yesterday, today, blockers. Three short lines.
Weekly report | Wins, numbers, problems, next week's focus, help needed.
Meeting agenda | Goal, topics with time boxes, who leads each, decisions needed.
Meeting minutes | Date, who came, decisions, actions with owners and dates.
Project kickoff message | Goal, scope, timeline, roles, how we'll talk, first steps.
Project wrap-up | What was delivered, results, thanks, lessons, what happens next.
Asking for a decision | Background in two lines, options with pros and cons, your recommendation, deadline.
Pushing back on a deadline | Show the workload, offer options (more time, less scope, more help), ask which they prefer.
Saying no to extra work | "I can do that if I move X. Which matters more?"
Delegating a task | What, why, by when, what good looks like, and when you'll check in.
Giving praise to a colleague | Specific thing, impact, said publicly if they like that.
Raising a concern | What you've noticed, why it matters, a suggestion, and an offer to help.
Reporting a mistake to your boss | Early, plain facts, the impact, what you've done, what you need.
Asking a busy colleague for help | Short, specific, timeboxed: "Have you got 10 minutes today to look at X?"
Explaining a technical issue to non-technical people | What's broken, what it means for them, when it's fixed, what to do now.
Writing a clear subject line | Say the topic and action: "Decision needed: new prices by Friday".
Writing a clear email | One topic, the ask in the first two lines, short paragraphs, bold the deadline.
Replying to all or not | Reply-all only if everyone needs your reply; otherwise reply to the sender.
Chasing an internal approval | Remind politely, say what's blocked, offer a quick call.
Onboarding a new starter | Welcome, first-week plan, key people, where things live, who to ask.
Performance review self-assessment | Achievements with numbers, what you learned, goals, support you need.
Giving a performance review | Facts and examples, strengths first, one or two growth areas, agree a plan.
Handling a difficult colleague | Talk privately, describe behaviour and impact, ask their view, agree what changes.
Managing a team conflict | Meet each person, then together; focus on the work and agree ground rules.
Communicating change | Why, what changes, what doesn't, when, how you'll support people.
Crisis update | What happened, what we know, what we're doing, when the next update is.
Client kickoff call | Introductions, goals, scope, timeline, how you'll communicate, next steps.
Client status call | Progress since last time, what's next, anything you need from them.
Scope creep reply | "Happy to add that. It's outside the original plan, so here's the extra cost and time."
Asking a client for content | List exactly what you need, examples, a deadline, and why it matters.
Chasing client feedback | Remind what you sent, ask two easy questions, offer a quick call.
Presenting a proposal | Their problem, your solution, results, price, timeline, next step.
Asking for a testimonial | Thank them, ask two questions to answer, offer to write a draft they approve.
Case study interview | Ask about the before, why they chose you, the process, the results.
Writing a bio | Who you are, what you do, for whom, one proof, one human detail.
Writing an "about us" | Why the business started, who it helps, how, and what makes it different.
Writing a service description | Who it's for, what's included, the result, the price, how to start.
Writing a price list | Clear names, what's included, price, any extras, how to book.
Writing a job advert | The role, what they'll do, what you need, what you offer, how to apply.
Writing an FAQ answer | Answer in the first sentence, then the detail.
Writing terms in plain English | Short headings, plain sentences, what they get, what you need, how to cancel.
Writing a press release | News in the headline, who/what/when/where/why in the first paragraph, a quote, contact.
Writing a newsletter | One main story, two short updates, one call to action.
Writing a team shout-out | Who, what they did, the impact, thank you.
Writing a policy announcement | What's changing, why, from when, what to do, who to ask.
""".strip()

# ---- 8. Customer service --------------------------------------------------------------------------------------
CUSTOMER = """
Greeting a customer | Warm hello, your name, "How can I help today?"
Taking a complaint | Listen fully, thank them, apologise for the experience, confirm the facts, say what happens next.
Calming an angry customer | Let them finish, name the feeling, lower your voice, focus on what you can do.
Saying sorry for a service failure | Apologise, own it, fix it, add a small goodwill gesture if fitting.
Explaining a policy kindly | Why the policy exists, what it means here, what you can still do.
Saying no to a customer | Empathise, explain, then offer what you can do instead.
Setting expectations | When they'll hear back, what will happen, what they need to do.
Handing over to a colleague | Explain the issue to the colleague so the customer doesn't repeat it.
Putting someone on hold | Ask first, say why and how long, thank them when you're back.
Ending a support chat | Check it's solved, recap, ask if there's anything else, thank them.
Following up after a fix | Check it's still working and if they're happy.
Handling a refund request | Check the order, confirm what's refundable, timescale, apologise for the hassle.
Handling a late delivery | Apologise, give the real status and new date, offer what you can.
Handling a wrong order | Apologise, fix fast (replacement or refund), make returning easy.
Responding to a one-star review | Thank them, apologise, take it offline with a contact, never argue publicly.
Responding to a five-star review | Thank them by name, mention the detail, invite them back.
Responding to a mixed review | Thank them, celebrate the good bit, address the issue, say what you've changed.
Responding to a fake review | Calm, factual: "We can't find a record of this visit, please contact us at..."; report it.
Handling a rude customer | Stay polite, set a boundary ("I want to help, I need us to keep it respectful"), escalate if needed.
Handling a customer who won't stop talking | Summarise what they've said, then steer to the next step.
Handling a confused customer | Slow down, one step at a time, check after each step.
Upselling kindly | Only suggest what helps them: "Many customers also add X because..."
Explaining a delay in a project | What's delayed, why, the new date, what you're doing.
Asking a customer for details | Explain why you need them and how they'll be used.
Getting a customer to confirm | Repeat back the key details and ask "Is that all correct?"
Handling a chargeback dispute | Facts, dates, proof of delivery and communication, calm and polite.
Booking confirmation message | Date, time, place, what to bring, how to change it.
No-show follow-up | Assume good intent, offer a new time, mention any policy gently.
Appointment reminder | 24 hours before, date, time, address, how to reschedule.
After-sale thank-you | Thank them, how to get help, a tip to get the most from it.
Welcome to a care plan | What's included, how to ask for changes, response time, how to cancel.
Asking a happy customer for a referral | Thank them, ask if they know anyone, offer the referral reward.
Win-back message | Miss you, what's new, a reason to come back, no guilt trip.
Responding on social media to a complaint | Public: apologise and move to DM. Private: solve it.
Answering "where's my order?" | Order status, tracking link, expected date, who to contact.
Handling a price complaint | Acknowledge, explain the value, offer options if you have them.
Customer feedback survey invite | Why it matters, how long it takes, the link, thank them.
Live chat style | Short messages, friendly, quick acknowledgement ("On it!"), clear answers.
Phone support style | Name, empathy, clear steps, recap, thanks.
Email support style | Answer first, steps numbered, links, sign-off with the next step.
""".strip()

# ---- 9. Social media and online replies -------------------------------------------------------------------------
ONLINE = """
Replying to a comment | Thank them, answer the question, ask one back to keep it going.
Replying to a question in comments | Short answer, point to more detail (bio link, DM).
Replying to a troll | Ignore, or one calm factual line, never argue. Hide or block if abusive.
Replying to a DM enquiry | Thank them, answer, one question to understand their need.
Instagram caption | A hook in the first line, a short story or tip, one call to action, a few relevant hashtags.
TikTok caption | Short hook, a question that invites comments, two or three hashtags.
LinkedIn post | A strong first line, a short story or lesson, a takeaway, a question at the end.
Facebook business post | What's new, why it matters to them, how to get it.
Google Business post | Offer or update, short description, a button-style call to action.
Story reply | React genuinely to what they posted; short and friendly.
Comment on someone else's post | Add value: a specific compliment, a question or a short tip. No pitch.
Bio writing | Who you help, how, a proof, a call to action.
Pinned post | Who you are, what you offer, proof, how to start.
Announcing a launch | What it is, who it's for, why now, how to get it.
Responding to a mention | Thank them and share if it fits.
Handling a public mistake | Own it quickly, correct it, thank whoever spotted it.
Polls and questions | Ask something easy to answer that tells you what people want.
Group chat etiquette | Keep it short, don't spam, reply in threads, mute when needed.
WhatsApp group announcement | Key info first, then details, one request.
Writing a hook | Start with a surprising fact, a bold claim, a question or a "you" problem.
Writing a call to action | One clear verb and what they'll get: "Reply 'yes' for a free preview."
Writing hashtags | Mix two big, two niche and one branded tag.
Emoji use | One or two that add meaning; none in formal messages.
Reply to "how much?" in comments | Give a starting price or range and invite a DM for details.
Reply to a collab request | Thank them, ask for details (audience, plan, fee), say when you'll decide.
Saying no to a collab | Thank them, a clear no, wish them well.
Responding to a complaint post | Apologise publicly, move to private, follow up publicly once solved.
Thanking new followers | A short welcome and what they can expect.
Influencer outreach | Why them, what you offer, a simple ask, no long pitch.
Community guidelines message | Friendly, clear rules, what happens if they're broken.
""".strip()

# ---- 10. Writing formats ----------------------------------------------------------------------------------------
FORMATS = """
Subject lines | Five options under 50 characters: one plain, one curious, one benefit, one question, one urgent.
Headlines | Five options: benefit, how-to, number list, question, bold claim.
One-liner | Say the whole thing in a single sentence under 20 words.
Bullet points | Turn a paragraph into three to five short bullets starting with verbs.
Numbered steps | Turn instructions into numbered steps, one action each.
Short summary | 50 words or fewer.
Executive summary | Bottom line, three key points, decision or action needed.
Abstract | Purpose, method, findings, conclusion in under 150 words.
Tagline | Under eight words, memorable, says the benefit.
Slogan options | Five short catchy lines in different styles.
Call script | Opening, questions, value line, handling no, close.
Meeting invite text | Purpose, agenda, time, link, what to prepare.
Survey questions | Clear, one idea each, mix of scales and open questions.
Interview questions | Open questions in order from easy to deep.
Talking points | Five short points to say in a meeting or call.
Speech outline | Opening hook, three points with a story each, close.
Presentation outline | Title, problem, solution, proof, plan, ask.
Slide titles | Each slide title says the takeaway, not just the topic.
Email template | Reusable version with [brackets] for the bits that change.
Text template | Short reusable message with [brackets].
Checklist | Turn a process into a tick-list.
Timeline | Turn events into a dated list.
Pros and cons | Two short lists and a one-line verdict.
Comparison table | Options as columns, criteria as rows.
Q&A format | Turn text into likely questions with short answers.
Story format | Turn facts into a short story with a beginning, middle and end.
Tweet-length | Under 280 characters.
Headline and subhead | A bold headline and a one-line explanation.
Before and after | Show the problem state and the result state side by side.
Problem, agitate, solve | The problem, why it hurts, how you fix it.
AIDA | Attention, Interest, Desire, Action.
Feature to benefit | Turn each feature into "so you can...".
FAB | Feature, Advantage, Benefit, for each selling point.
4 Cs check | Clear, concise, correct, courteous: fix anything that fails.
Plain English rewrite | Short words, active voice, under 20 words per sentence.
Accessibility check | Plain words, clear headings, descriptive links, no meaning carried by colour alone.
Proofread | Fix spelling, grammar and punctuation without changing the voice.
Make it scannable | Headings, bold key words, short paragraphs, bullets.
Cut the fluff | Remove filler words, repetition and throat-clearing openers.
Reading age check | Rewrite for a reading age of about nine to eleven.
""".strip()

# ---- 11. Phrase banks -----------------------------------------------------------------------------------------
PHRASES = """
Ways to say thank you | "Thanks so much for...", "I really appreciate...", "That was so kind of you.", "You've made my day."
Ways to say sorry | "I'm sorry for...", "I apologise for...", "That's on me.", "I should have..."
Ways to say no | "I can't this time.", "That won't work for me.", "I'll have to pass.", "Not right now, thanks."
Ways to say yes | "Happy to.", "Count me in.", "Absolutely.", "That works for me."
Ways to say "per my last email" | "Just to recap...", "Bringing this back to the top...", "In case it got buried..."
Ways to follow up | "Just checking in on...", "Any thoughts on...?", "Is this still on your radar?"
Ways to ask for help | "Could you help me with...?", "Have you got a minute for...?", "I'd value your view on..."
Ways to disagree politely | "I see it a bit differently.", "Have we thought about...?", "I'm not sure that works because..."
Ways to agree | "Exactly.", "Good point.", "I'm with you.", "That makes sense."
Ways to give good news | "Great news!", "I'm pleased to say...", "You'll be glad to hear..."
Ways to give bad news | "Unfortunately...", "I'm afraid...", "I wish I had better news, but..."
Ways to say "I don't know" | "Let me find out.", "Good question, I'll check.", "I'm not sure yet."
Ways to end an email | "Kind regards", "Best wishes", "Thanks", "Speak soon", "All the best"
Ways to start an email | "Hi [name],", "Hello [name],", "Dear [name]," (formal), "Good morning [name],"
Ways to show empathy | "That sounds really hard.", "I can see why you're upset.", "I'd feel the same."
Ways to encourage | "You've got this.", "Look how far you've come.", "That's real progress."
Ways to compliment work | "This is really clear.", "Great attention to detail.", "This made my job easier."
Ways to buy time | "Let me get back to you on that.", "Can I think about it overnight?", "I'll check and confirm."
Ways to set a boundary | "I'm not available then.", "I don't discuss that.", "I need to stop at 5."
Ways to change topic | "On another note...", "Before I forget...", "That reminds me..."
Ways to interrupt politely | "Sorry to jump in...", "Can I add something?", "Just to build on that..."
Ways to end a call | "I'll let you go.", "Thanks for your time.", "Let's speak next week."
Ways to say goodbye | "Take care.", "Speak soon.", "Have a lovely day.", "Until next time."
Ways to say "calm down" without saying it | "Let's take a breath.", "I want to understand.", "Let's sort this together."
Ways to accept a compliment | "Thank you!", "That means a lot.", "I'm glad you liked it."
Ways to ask for feedback | "What could be better?", "What worked for you?", "What would you change?"
Ways to remind someone | "A friendly reminder that...", "Just a heads-up...", "Quick nudge on..."
Ways to say "it's urgent" | "Time-sensitive:", "Needed by 3pm today:", "Could you prioritise...?"
Ways to say "well done" | "Brilliant work.", "Nailed it.", "That was impressive."
Ways to welcome someone | "Welcome aboard!", "So glad you're here.", "Great to have you with us."
Ways to say "I miss you" | "Been thinking of you.", "It's been too long.", "Fancy catching up?"
Ways to check in | "How are things?", "How are you holding up?", "How's your week going?"
Ways to say "I'm busy" | "I'm at capacity this week.", "Can we look at this next week?", "My plate's full until Friday."
Ways to negotiate | "Is there any flexibility on...?", "What could you do on price if...?", "Could we meet in the middle?"
Ways to close a sale | "Shall we get started?", "Want me to send the link?", "Which plan suits you best?"
Ways to handle "no" in sales | "Thanks for being straight with me.", "Mind if I ask what made it a no?", "Can I check back in the spring?"
Ways to show you're listening | "Go on.", "Tell me more.", "What happened next?", "So you mean..."
Ways to reassure | "We've got this.", "You're in safe hands.", "Here's exactly what happens next."
Ways to apologise to a customer | "I'm sorry we let you down.", "That's not the standard we aim for.", "Let me put this right."
Ways to say thanks for waiting | "Thanks for your patience.", "Sorry for the wait.", "Thanks for bearing with us."
""".strip()

# ---- 12. Family, friends and relationships ----------------------------------------------------------------------
PERSONAL = """
Telling a partner you're hurt | Pick a calm time, "I felt hurt when...", say what you need, listen to their side.
Asking a partner for more help at home | Specific tasks, not "you never help"; agree who does what.
Planning a date or plans together | Offer two options and a time, ask which they'd prefer.
Long-distance check-in | Share one real detail of your day, ask about theirs, plan the next call.
Saying "I love you" in new ways | Mention a specific thing they do that you love.
Talking to a friend who's drifted | "I miss our chats. Fancy a catch-up?" No blame.
Ending a friendship kindly | Honest, short, no list of faults, wish them well.
Asking a friend to repay money | Friendly, the amount, a date, an easy way to pay.
Lending money conversation | Agree the amount, repayment date and what happens if it's late, in writing.
Telling family about big news | Choose the moment, the news first, then how you feel, then their questions.
Telling family you can't visit | Thank them, a clear no, an honest reason, suggest another time.
Talking to parents about care | Ask what they want first, share your worries gently, look at options together.
Talking to kids about divorce | Together if possible, simple words, not their fault, what stays the same.
Talking to kids about death | Use real words ("died"), keep it simple, answer questions honestly, share feelings.
Praising a child | Praise effort and choices, not just results: "You kept trying."
Setting rules with teenagers | Explain why, agree together, write them down, keep them consistent.
Asking a neighbour about noise | Friendly, in person, specific times, ask if there's a fix that works for both.
Welcoming a new neighbour | Short hello, your name, one useful local tip.
Talking to a doctor | Write symptoms, dates and questions first; repeat back the plan.
Talking to a teacher | Ask about progress and how to help at home; agree a follow-up.
Talking to a landlord | In writing, the issue, dates, photos, what you need and by when.
Talking to your bank | Have your details ready, write down names and reference numbers.
Making a formal complaint to a company | Facts, dates, reference numbers, what you want, by when, and the next step.
Asking for a refund in a shop | Receipt, calm, what's wrong, what you'd like.
Wedding or party speech | Thank hosts, a short story, a warm wish, a toast.
Eulogy | Who they were, a few stories, what they taught you, a goodbye. Five minutes or less.
Birthday message | Their name, a memory or quality you love, a wish for the year.
Anniversary message | A shared memory, what they mean to you, looking forward.
New baby message | Congratulations, welcome the baby by name, an offer of help (food, errands).
Sympathy card | "I'm so sorry for your loss.", a memory, "Thinking of you."
Graduation message | Congratulations, what it took, excitement for what's next.
Retirement message | Thanks, a highlight of their work, wishes for what's next.
Holiday greetings | Warm wish, a line about the year, looking forward to next.
Asking someone out | Simple and specific: "Would you like to get coffee on Saturday?"
Turning someone down kindly | Thank them, a clear no, no false hope.
""".strip()

# ---- Quick tips Alfred can say any time -------------------------------------------------------------------------
TIPS = [
    "Put the ask in the first two lines. People decide whether to reply from the opening.",
    "One message, one topic. Two asks in one email usually get one answer.",
    "Before you send anything while annoyed, wait 10 minutes and read it out loud.",
    "Swap 'just' and 'sorry to bother you' for a plain, polite ask. You'll sound more confident.",
    "End with a question that's easy to answer, like yes or no or a choice of two times.",
    "Use their name once. It makes a message feel written for them.",
    "If a reply needs more than three back-and-forths, suggest a quick call.",
    "Listen to understand, not to reply. Repeat back what you heard before giving your view.",
    "Bad news travels best early. Telling someone a day before the deadline beats a day after.",
    "Specific thanks land better than big thanks: say exactly what they did.",
    "Pause after you ask a question. The silence does the work.",
    "Short sentences are easier to trust. Aim for under 20 words each.",
    "In a disagreement, argue with the idea, never the person.",
    "Write the subject line last, once you know what the message really says.",
    "Read your message as the other person. What would you want to know first?",
    "A good follow-up adds something new, not just 'any update?'.",
    "Name the feeling before you fix the problem: 'That sounds frustrating.'",
    "Ask 'Do you want advice or just to vent?' and you'll get it right more often.",
    "Confirm agreements in writing straight after a call. It saves arguments later.",
    "Cut every word that doesn't change the meaning.",
]
