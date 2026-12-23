# -*- coding: utf-8 -*-

import pygame
import pibooth
from pibooth.language import get_translated_text
from pibooth.utils import LOGGER, get_crash_message, PoolingTimer, get_event_pos


class ViewPlugin(object):

    """Plugin to manage the pibooth window dans transitions.
    """

    name = 'pibooth-core:view'

    def __init__(self, plugin_manager):
        self._pm = plugin_manager
        self.count = 0
        self.forgotten = False
        self.delete_step = None
        # Seconds to display the failed message
        self.failed_view_timer = PoolingTimer(2)
        # Seconds between each animated frame
        self.animated_frame_timer = PoolingTimer(0)
        # Seconds before going back to the start
        self.choose_timer = PoolingTimer(30)
        # Seconds to display the selected layout
        self.layout_timer = PoolingTimer(4)
        # Seconds to wait for an answer to 'another one?' (session mode)
        self.another_timer = PoolingTimer(15)
        # Seconds to display the selected layout
        self.print_view_timer = PoolingTimer(0)
        # Seconds to display the selected layout
        self.finish_timer = PoolingTimer(1)

    @pibooth.hookimpl
    def state_failsafe_enter(self, win):
        win.show_oops()
        self.failed_view_timer.start()
        LOGGER.error(get_crash_message())

    @pibooth.hookimpl
    def state_failsafe_validate(self):
        if self.failed_view_timer.is_timeout():
            return 'wait'

    @pibooth.hookimpl
    def state_wait_enter(self, cfg, app, win):
        self.forgotten = False
        if app.previous_animated:
            previous_picture = next(app.previous_animated)
            # Reset timeout in case of settings changed
            self.animated_frame_timer.timeout = cfg.getfloat('WINDOW', 'animate_delay')
            self.animated_frame_timer.start()
        else:
            previous_picture = app.previous_picture

        win.show_intro(previous_picture, self._can_reprint(cfg, app))
        if app.printer.is_installed():
            win.set_print_number(len(app.printer.get_all_tasks()), not app.printer.is_ready())

    @staticmethod
    def _can_reprint(cfg, app):
        """Return True if the guests may print the previous picture again.
        """
        return cfg.printing_mode() != 'off' and app.printer.is_ready() and app.count.remaining_duplicates > 0

    @pibooth.hookimpl
    def state_wait_do(self, cfg, app, win, events):
        if app.previous_animated and self.animated_frame_timer.is_timeout():
            previous_picture = next(app.previous_animated)
            win.show_intro(previous_picture, self._can_reprint(cfg, app))
            self.animated_frame_timer.start()
        else:
            previous_picture = app.previous_picture

        event = app.find_print_status_event(events)
        if event and app.printer.is_installed():
            tasks = app.printer.get_all_tasks()
            win.set_print_number(len(tasks), not app.printer.is_ready())

        if app.find_print_event(events) or (win.get_image() and not previous_picture):
            win.show_intro(previous_picture, self._can_reprint(cfg, app))

    @pibooth.hookimpl
    def state_wait_validate(self, cfg, app, events):
        if app.find_capture_event(events):
            if cfg.is_session_mode():
                return 'preview'
            if len(app.capture_choices) > 1:
                return 'choose'
            if cfg.getfloat('WINDOW', 'chosen_delay') > 0:
                return 'chosen'
            return 'preview'

    @pibooth.hookimpl
    def state_wait_exit(self, win):
        self.count = 0
        win.show_image(None)  # Clear currently displayed image

    @pibooth.hookimpl
    def state_choose_enter(self, app, win):
        LOGGER.info("Show picture choice (nothing selected)")
        win.set_print_number(0, False)  # Hide printer status
        win.show_choice(app.capture_choices)
        self.choose_timer.start()

    @pibooth.hookimpl
    def state_choose_validate(self, cfg, app):
        if app.capture_nbr:
            if cfg.getfloat('WINDOW', 'chosen_delay') > 0:
                return 'chosen'
            else:
                return 'preview'
        elif self.choose_timer.is_timeout():
            return 'wait'

    @pibooth.hookimpl
    def state_chosen_enter(self, cfg, app, win):
        LOGGER.info("Show picture choice (%s captures selected)", app.capture_nbr)
        win.show_choice(app.capture_choices, selected=app.capture_nbr)

        # Reset timeout in case of settings changed
        self.layout_timer.timeout = cfg.getfloat('WINDOW', 'chosen_delay')
        self.layout_timer.start()

    @pibooth.hookimpl
    def state_chosen_validate(self):
        if self.layout_timer.is_timeout():
            return 'preview'

    @staticmethod
    def _show_capture_number(cfg, app, win, count):
        if cfg.is_session_mode():
            # No known total: one filled dot per capture of the session
            win.set_capture_number(count, count)
        else:
            win.set_capture_number(count, app.capture_nbr)

    @pibooth.hookimpl
    def state_preview_enter(self, cfg, app, win):
        self.count += 1
        self._show_capture_number(cfg, app, win, self.count)

    @pibooth.hookimpl
    def state_preview_validate(self):
        return 'capture'

    @pibooth.hookimpl
    def state_capture_do(self, cfg, app, win):
        self._show_capture_number(cfg, app, win, self.count)

    @pibooth.hookimpl
    def state_capture_validate(self, cfg, app):
        if cfg.is_session_mode():
            # The session plugin counts the capture on exit of this state
            if app.session.max_captures is not None and self.count >= app.session.max_captures:
                LOGGER.info("Session full (%s captures)", self.count)
                return 'processing'
            return 'another'
        if self.count >= app.capture_nbr:
            return 'processing'
        return 'preview'

    @pibooth.hookimpl
    def state_another_enter(self, cfg, app, win):
        LOGGER.info("Ask for another capture (%s taken)", app.session.captures_count)
        win.show_another()
        # Reset timeout in case of settings changed
        self.another_timer.timeout = cfg.getfloat('WINDOW', 'another_delay')
        self.another_timer.start()

    @pibooth.hookimpl
    def state_another_validate(self, app, events):
        event = app.find_choice_event(events)
        if event and event.key == pygame.K_LEFT:
            return 'preview'
        if event and event.key == pygame.K_RIGHT:
            return 'processing'
        if self.another_timer.is_timeout():
            # Nobody answers: the guests have left, never continue their session
            LOGGER.info("No answer, close the session")
            return 'processing'

    @pibooth.hookimpl
    def state_processing_enter(self, win):
        win.show_work_in_progress()

    @pibooth.hookimpl
    def state_processing_validate(self, cfg, app):
        if app.printer.is_ready() and cfg.print_view_delay() > 0\
                and app.count.remaining_duplicates > 0:
            return 'print'
        return 'finish'  # Can not print

    @pibooth.hookimpl
    def state_print_enter(self, cfg, app, win):
        LOGGER.info("Display the final picture")
        win.show_print(app.previous_picture)
        win.set_print_number(len(app.printer.get_all_tasks()), not app.printer.is_ready())

        # Reset timeout in case of settings changed
        self.print_view_timer.timeout = cfg.print_view_delay()
        self.print_view_timer.start()

    @pibooth.hookimpl
    def state_print_validate(self, app, win, events):
        printed = app.find_print_event(events)
        self.forgotten = app.find_capture_event(events)
        if self.print_view_timer.is_timeout() or printed or self.forgotten:
            if printed:
                win.set_print_number(len(app.printer.get_all_tasks()), not app.printer.is_ready())
            return 'finish'

    def _show_result(self, cfg, app, win):
        win.show_finished(app.previous_picture, getattr(app.session, 'url', None))
        if cfg.getboolean('WINDOW', 'delete_button') and app.previous_picture_file:
            win.show_delete_button(get_translated_text('delete_button') or 'Delete')

    @pibooth.hookimpl
    def state_finish_enter(self, cfg, app, win):
        self.delete_step = None
        if cfg.getfloat('WINDOW', 'finish_picture_delay') > 0 and not self.forgotten:
            self._show_result(cfg, app, win)
            timeout = cfg.getfloat('WINDOW', 'finish_picture_delay')
        else:
            win.show_finished()
            timeout = 1

        # Reset timeout in case of settings changed
        self.finish_timer.timeout = timeout
        self.finish_timer.start()

    @staticmethod
    def _touched(win, rect, events):
        for event in events:
            if (event.type == pygame.MOUSEBUTTONUP and event.button in (1, 2, 3)) or event.type == pygame.FINGERUP:
                if rect.collidepoint(get_event_pos(win.get_rect().size, event)):
                    return True
        return False

    def _restart_finish_timer(self, timeout):
        self.finish_timer.timeout = timeout
        self.finish_timer.start()

    @pibooth.hookimpl
    def state_finish_do(self, cfg, app, win, events):
        """'Oops, delete' button: ask, then delete the picture of the session."""
        if self.delete_step is None:
            if win.delete_button and self._touched(win, win.delete_button, events):
                self.delete_step = 'confirm'
                win.show_delete_confirm()
                self._restart_finish_timer(max(10.0, cfg.getfloat('WINDOW', 'another_delay')))
        elif self.delete_step == 'confirm':
            if app.find_capture_event(events):  # Left: yes
                self._pm.hook.pibooth_session_delete(cfg=cfg, app=app)
                self.delete_step = 'deleted'
                win.show_deleted()
                self._restart_finish_timer(3)
            elif app.find_print_event(events):  # Right: keep it
                self.delete_step = None
                self._show_result(cfg, app, win)
                self._restart_finish_timer(cfg.getfloat('WINDOW', 'finish_picture_delay'))

    @pibooth.hookimpl
    def state_finish_validate(self):
        if self.finish_timer.is_timeout():
            return 'wait'
