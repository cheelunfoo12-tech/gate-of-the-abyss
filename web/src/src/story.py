"""Story banner presentation for the Gate of the Abyss campaign."""

from dataclasses import dataclass
from typing import Optional

@dataclass
class StoryBanner:
    """Fading narrative banner displayed at the top-center of the screen."""

    text: str
    duration: float = 5.5
    age: float = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        return self.age < self.duration


def trigger_story_banner(current: Optional[StoryBanner], text: str, duration: float = 5.5) -> StoryBanner:
    """Create a new StoryBanner."""
    return StoryBanner(text=text, duration=duration)
