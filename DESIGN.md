---
version: alpha
name: Blood Blender
description: A native 3D workspace with Blender’s editor layout and neutral controls.
colors:
  base: "#0A0A0A"
  panel: "#161616"
  bar: "#222222"
  primary: "#FFFFFF"
typography:
  body:
    fontFamily: system-ui
    fontSize: 13px
rounded:
  control: 6px
  menu: 12px
spacing:
  header: 32px
  top: 36px
  status: 24px
---
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# Blood Blender

## Overview

The scene is the focal point. Keep Blender’s editor names, workspace order and keymap. Layout opens with the 3D Viewport above the Timeline, and the Outliner above Properties on the right. Keep the native window frame and leave room for the platform’s own controls.

## Colors

Use `base` for the shared edges between areas, `panel` behind editor contents and `bar` behind their headers. Layer white ink over these surfaces for text, hover and selection. Use a quieter ink step for units, shortcuts and secondary labels. Keep axis colors and the orange selection outline in the viewport, not in application chrome.

## Typography

Use the host’s regular sans face and Blender’s capitalization. Keep values in a shared right-aligned column. Distinguish a section by spacing or emphasis, not capital letters.

## Layout

Use the same header height and centerline across adjacent editors. Give every control in a row the same height. Place workspace names directly above the content. Draw one shared edge between areas; don’t frame each panel separately.

## Components

Controls use flat fills and a small increase in ink on hover. Give menus a soft shadow rather than an outline. Keep the operator’s label on the left and its shortcut on the right. Search uses the same registry as the menus, keymap and agent.
