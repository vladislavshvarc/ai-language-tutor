# AI language tutor

A personal language tutor for Claude: short lessons, instant checks, flashcards and progress that carries over from chat to chat.

## Start

1. Clone the repository - this folder will keep your progress:
   ```
   git clone https://github.com/vladislavshvarc/ai-language-tutor.git ~/Documents/Languages
   ```
2. Add the skill to Claude: pack it and upload `language-tutor.skill` in Claude's settings, Skills section.
   ```
   cd ~/Documents/Languages/skill && zip -r ../language-tutor.skill language-tutor
   ```
3. Connect the `Languages` folder to Claude and just write:

   > Hi, let's start learning French.

   Any language works - French, Spanish, German, Russian… Claude sets everything else up by itself.

Optional: real voices for listening and voice messages need the speech models (~4 GB): `sh setup/download_models.sh`. Without them the tutor still works.

Your progress, words and recordings stay in this folder and never go to git. To update the tutor: `git pull`, then repack and re-upload the skill (step 2).

## Licences

The skill's code and texts are by the repository author. The models are downloaded from their authors' sites and are not part of the repository. Background recordings and voice samples are distributed under their own licences (CC0, CC BY, CC BY-SA, CC BY-NC) - authors and sources in [THIRD_PARTY.md](THIRD_PARTY.md). For personal study.
