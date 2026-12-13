"""Campaign coordinates shared by encounters, checkpoints and navigation."""

CHAPTER_COUNT = 5
LEVELS_PER_CHAPTER = 20
TOTAL_LEVELS = CHAPTER_COUNT * LEVELS_PER_CHAPTER
BONUS_LEVELS = (7, 17)
BOSS_LEVELS = (10, 20)
REST_INTERVAL = 5


def bosses_before(index):
    chapter, offset = divmod(index, LEVELS_PER_CHAPTER)
    return chapter * 2 + int(offset >= 10)


def legacy_index(index):
    """Keep old chapter/local progress; an old final remains a chapter final."""
    chapter, offset = divmod(index, 10)
    return chapter * LEVELS_PER_CHAPTER + (19 if offset == 9 else offset)
