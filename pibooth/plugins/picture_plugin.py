# -*- coding: utf-8 -*-

import os
import shutil
import os.path as osp
import itertools
from datetime import datetime
import pibooth
from pibooth.utils import LOGGER, PoolingTimer
from pibooth.pictures import get_picture_factory
from pibooth.pictures.pool import PicturesFactoryPool
from pibooth.session import pick_captures
from pibooth import layouts
from pibooth.layouts import faces, tone


class PicturePlugin(object):

    """Plugin to build the final picture.
    """

    name = 'pibooth-core:picture'

    def __init__(self, plugin_manager):
        self._pm = plugin_manager
        self.factory_pool = PicturesFactoryPool()
        self.picture_destroy_timer = PoolingTimer(0)
        self.second_previous_picture = None
        self.texts_vars = {}
        self._templates = None
        self._templates_dir = None

    def _get_templates(self, cfg):
        """Return the layout templates (embedded and from the configured
        directory), loaded once.
        """
        directory = cfg.getpath('PICTURE', 'layout_directory')
        if self._templates is None or directory != self._templates_dir:
            dirs = [layouts.TEMPLATES_DIR] + ([directory] if directory else [])
            self._templates = layouts.load_templates(dirs)
            self._templates_dir = directory
        return self._templates

    @staticmethod
    def _layout_variables(cfg, app):
        """Return the values of the variables of the layout texts.
        """
        date = cfg.get('PICTURE', 'layout_date').strip('"')
        if not date:
            date = datetime.strptime(app.capture_date, "%Y-%m-%d-%H-%M-%S").strftime('%d.%m.%Y')
        variables = {'date': date}
        for name in ('event', 'place', 'accent', 'verse', 'verse_ref', 'claim', 'url', 'bubble'):
            variables[name] = cfg.get('PICTURE', 'layout_' + name).strip('"')
        for name in ('names', 'age'):
            variables[name] = cfg.get('EVENT', name).strip('"')
        variables['logo'] = cfg.getpath('PICTURE', 'layout_logo')
        return variables

    def _build_from_template(self, cfg, app, captures):
        """Build the final picture with a layout template, return None if the
        style has no template.
        """
        style = cfg.event_style()
        template = layouts.choose(self._get_templates(cfg), style, len(captures))
        if not template:
            LOGGER.warning("No layout template of style '%s' for %s capture(s)", style, len(captures))
            return None
        LOGGER.info("Creating the final picture with the layout '%s'", template.name)
        try:
            return layouts.render(template, captures[:template.captures], self._layout_variables(cfg, app))
        except (ValueError, OSError) as ex:
            LOGGER.error("Layout '%s' can not be drawn: %s", template.name, ex)
            return None

    def _reset_vars(self, app):
        """Destroy final picture (can not be used anymore).
        """
        self.factory_pool.clear()
        app.previous_picture = None
        app.previous_animated = None
        app.previous_picture_file = None

    @pibooth.hookimpl(hookwrapper=True)
    def pibooth_setup_picture_factory(self, cfg, opt_index, factory):

        outcome = yield  # all corresponding hookimpls are invoked here
        factory = outcome.get_result() or factory

        factory.set_margin(cfg.getint('PICTURE', 'margin_thick'))

        backgrounds = cfg.gettuple('PICTURE', 'backgrounds', ('color', 'path'), 2)
        factory.set_background(backgrounds[opt_index])

        overlays = cfg.gettuple('PICTURE', 'overlays', 'path', 2)
        if overlays[opt_index]:
            factory.set_overlay(overlays[opt_index])

        texts = [cfg.get('PICTURE', 'footer_text1').strip('"').format(**self.texts_vars),
                 cfg.get('PICTURE', 'footer_text2').strip('"').format(**self.texts_vars)]
        colors = cfg.gettuple('PICTURE', 'text_colors', 'color', len(texts))
        text_fonts = cfg.gettuple('PICTURE', 'text_fonts', str, len(texts))
        alignments = cfg.gettuple('PICTURE', 'text_alignments', str, len(texts))
        if any(elem != '' for elem in texts):
            for params in zip(texts, text_fonts, colors, alignments):
                factory.add_text(*params)

        if cfg.getboolean('PICTURE', 'captures_cropping'):
            factory.set_cropping()

        if cfg.getboolean('GENERAL', 'debug'):
            factory.set_outlines()

        outcome.force_result(factory)

    @pibooth.hookimpl
    def pibooth_cleanup(self):
        self.factory_pool.quit()

    @pibooth.hookimpl
    def state_failsafe_enter(self, app):
        self._reset_vars(app)

    @pibooth.hookimpl
    def state_wait_enter(self, cfg, app):
        animated = self.factory_pool.get()
        if cfg.getfloat('WINDOW', 'wait_picture_delay') == 0:
            # Do it here to avoid a transient display of the picture
            self._reset_vars(app)
        elif animated:
            app.previous_animated = itertools.cycle(animated)

        # Reset timeout in case of settings changed
        self.picture_destroy_timer.timeout = max(0, cfg.getfloat('WINDOW', 'wait_picture_delay'))
        self.picture_destroy_timer.start()

    @pibooth.hookimpl
    def state_wait_do(self, cfg, app):
        if cfg.getfloat('WINDOW', 'wait_picture_delay') > 0 and self.picture_destroy_timer.is_timeout()\
                and app.previous_picture_file:
            self._reset_vars(app)

    @pibooth.hookimpl
    def pibooth_session_delete(self, cfg, app):
        """Remove the files of the session and forget the picture (it would
        be shown on the start view)."""
        for savedir in cfg.gettuple('GENERAL', 'directory', 'path'):
            picture = osp.join(savedir, app.picture_filename)
            if osp.isfile(picture):
                os.remove(picture)
            rawdir = osp.join(savedir, "raw", app.capture_date)
            if osp.isdir(rawdir):
                shutil.rmtree(rawdir, ignore_errors=True)
        LOGGER.info("Picture of the session deleted by the guests")
        app.previous_picture = self.second_previous_picture
        app.previous_picture_file = None
        app.previous_animated = None

    @pibooth.hookimpl
    def state_processing_enter(self, app):
        self.second_previous_picture = app.previous_picture
        self._reset_vars(app)

    @pibooth.hookimpl
    def state_processing_do(self, cfg, app):
        self.texts_vars['date'] = datetime.strptime(app.capture_date, "%Y-%m-%d-%H-%M-%S")
        self.texts_vars['count'] = app.count

        LOGGER.info("Saving raw captures")
        captures = app.camera.get_captures()

        if cfg.is_session_mode():
            # All captures are saved, at most 4 of them are assembled
            assembled = pick_captures(captures, 4)
            app.capture_nbr = len(assembled)
        else:
            assembled = captures

        app.dark_captures = 0
        if cfg.getboolean('PICTURE', 'skip_dark_captures'):
            good = [capture for capture in assembled if not tone.is_dark(capture)]
            if not good:
                LOGGER.warning("All captures are dark (flash not fired?)")
            elif len(good) < len(assembled):
                app.dark_captures = len(assembled) - len(good)
                LOGGER.warning("%s dark capture(s) left out of the picture (flash not fired?)", app.dark_captures)
                assembled = good
                app.capture_nbr = len(good)
        if cfg.getboolean('PICTURE', 'auto_exposure'):
            LOGGER.info("Correcting the exposure of the captures from the faces")
            assembled = [tone.auto_exposure(capture, faces.detect(capture)) for capture in assembled]

        if app.capture_nbr in app.capture_choices:
            idx = app.capture_choices.index(app.capture_nbr)
        else:
            idx = 0

        for savedir in cfg.gettuple('GENERAL', 'directory', 'path'):
            rawdir = osp.join(savedir, "raw", app.capture_date)
            os.makedirs(rawdir)

            for capture in captures:
                count = captures.index(capture)
                capture.save(osp.join(rawdir, "pibooth{:03}.jpg".format(count)))

        picture = None
        if cfg.event_style():
            picture = self._build_from_template(cfg, app, assembled)
        if picture is not None:
            app.previous_picture = picture
            for savedir in cfg.gettuple('GENERAL', 'directory', 'path'):
                app.previous_picture_file = osp.join(savedir, app.picture_filename)
                layouts.save(picture, app.previous_picture_file)
            return

        LOGGER.info("Creating the final picture")
        default_factory = get_picture_factory(assembled, cfg.get('PICTURE', 'orientation'))
        factory = self._pm.hook.pibooth_setup_picture_factory(cfg=cfg,
                                                              opt_index=idx,
                                                              factory=default_factory)
        app.previous_picture = factory.build()

        for savedir in cfg.gettuple('GENERAL', 'directory', 'path'):
            app.previous_picture_file = osp.join(savedir, app.picture_filename)
            factory.save(app.previous_picture_file)

        if cfg.getboolean('WINDOW', 'animate') and len(captures) > 1:
            LOGGER.info("Asyncronously generate pictures for animation")
            for capture in captures:
                default_factory = get_picture_factory((capture,), cfg.get(
                    'PICTURE', 'orientation'), force_pil=True, dpi=200)
                factory = self._pm.hook.pibooth_setup_picture_factory(cfg=cfg,
                                                                      opt_index=idx,
                                                                      factory=default_factory)
                factory.set_margin(factory._margin // 3)  # 1/3 since DPI is divided by 3
                self.factory_pool.add(factory)

    @pibooth.hookimpl
    def state_processing_exit(self, app):
        app.count.taken += 1  # Do it here because 'print' state can be skipped

    @pibooth.hookimpl
    def state_print_do(self, cfg, app, events):
        if app.find_capture_event(events):

            LOGGER.info("Moving the picture in the forget folder")
            for savedir in cfg.gettuple('GENERAL', 'directory', 'path'):
                forgetdir = osp.join(savedir, "forget")
                if not osp.isdir(forgetdir):
                    os.makedirs(forgetdir)
                os.rename(osp.join(savedir, app.picture_filename), osp.join(forgetdir, app.picture_filename))

            self._reset_vars(app)
            app.count.forgotten += 1
            app.previous_picture = self.second_previous_picture

            # Deactivate the print function for the backuped picture
            # as we don't known how many times it has already been printed
            app.count.remaining_duplicates = 0
