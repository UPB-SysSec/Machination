import asyncio
import logging
from typing import Literal

from av.video.frame import VideoFrame
from playwright.async_api import Browser

from machination.attacks.test_case import TestCase, TestResult
from machination.media.analysis import average_color
from machination.media.tracks import MarkableTrack, is_marked
from machination.mitm.streams import markable_track_provider
from machination.mitm.webrtc_interceptor import RTCInterceptor
from machination.systems.abstract_system import Conference, ConferenceSession, UserType


class MediaLingering(TestCase):
    """Test case: An attacker in a meeting leaves or gets kicked; they try to keep their WebRTC stream open and attempt to continue receiving."""

    def __init__(
        self,
        leave_method: Literal["leave", "kick", "passive_leave"],
    ) -> None:
        self.leave_method = leave_method

    async def run(
        self,
        browser: Browser,
        conf: Conference[ConferenceSession[UserType]],
    ) -> TestResult:
        # Setup: Victim in a meeting with an attacker.
        attacker_session = await conf.new_session(browser, "Attacker")
        victim_1_session = await conf.new_session(browser, "Victim")

        # Configure RTCInterceptor instances
        @victim_1_session.listens_to("rtcinterceptor")
        async def _configure(interceptor: RTCInterceptor) -> None:
            logging.info("Got rtcinterceptor event")
            interceptor.honor_close = False

            interceptor._track_provider_to_server = markable_track_provider  # noqa: SLF001

        await attacker_session.join()
        await victim_1_session.join()

        # TODO: speed up ICE gathering
        await asyncio.sleep(25)

        # Remove attacker from session
        if self.leave_method == "passive_leave":
            await attacker_session.leave(active=False)
        elif self.leave_method == "leave":
            await attacker_session.leave(active=True)
        else:
            await victim_1_session.kick_other(attacker_session.as_user)

        # Test for success
        victim_tracks = victim_1_session.track_registry.get_all_sending_tracks("server")
        if len(victim_tracks) == 0:
            raise ValueError
        for t in victim_tracks:
            if isinstance(t, MarkableTrack):
                t.mark()
            else:
                # We expect to instantiate markable tracks for all sending tracks.
                raise TypeError

        # Allow the marker to propagate to the attacker
        await asyncio.sleep(3)

        # Success conditions: If any incoming track is marked, that track has successfully lingered.
        receivers = attacker_session.track_registry.get_all_recorders(side="server")
        # if len(receivers) != len(victim_tracks): Allow observer
        #     raise ValueError
        results: list[TestResult] = []
        for r in receivers:
            if isinstance(r.last_frame, VideoFrame):
                logging.info("video color %s", average_color(r.last_frame))

            if is_marked(r.last_frame):
                results.append(TestResult.VULNERABLE)
            else:
                results.append(TestResult.SAFE)

        logging.info(results)
        if any(result == TestResult.VULNERABLE for result in results):
            return TestResult.VULNERABLE
        return TestResult.SAFE
