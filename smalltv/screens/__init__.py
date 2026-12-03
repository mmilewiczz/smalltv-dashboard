# -*- coding: utf-8 -*-
"""Rejestr ekranów. Kolejność tutaj = domyślna kolejność rotacji."""
from .air import AirScreen
from .alert import ALERT_DEFAULTS
from .bigdate import BigDateScreen
from .calendar import CalendarScreen
from .gallery import GalleryScreen
from .claude import ClaudeScreen
from .countdown import CountdownScreen
from .github import GitHubScreen
from .media import MediaScreen
from .news import NewsScreen
from .pc import PcScreen
from .steam import SteamScreen
from .weather import WeatherScreen

SCREEN_CLASSES = [ClaudeScreen, BigDateScreen, WeatherScreen, PcScreen, MediaScreen, NewsScreen, SteamScreen, CalendarScreen, CountdownScreen,
                  AirScreen, GitHubScreen, GalleryScreen]
BY_KEY = {cls.KEY: cls for cls in SCREEN_CLASSES}

__all__ = ["SCREEN_CLASSES", "BY_KEY", "ALERT_DEFAULTS"]
