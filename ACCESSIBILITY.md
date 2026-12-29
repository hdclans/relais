# Accessibility

TeamPaste should work for every member of a team.

**What is checked at every change**, by automatic tests in a real browser: the axe rules (WCAG 2.2, A and AA) on the app and the sign-in page; layouts from 320 to 1440 px wide; "Reduce motion", which stops every animation.

**By design:** text contrast of 4.5:1 or more, a visible focus, names on the icon buttons, errors announced to screen readers, no information given by colour alone.

**Known limits:** automatic tests find only part of the problems. No full review has been made with a screen reader yet, and dropping files needs a mouse (the same area opens the file picker from the keyboard).

Something blocks you? [Open an issue](https://github.com/hdclans/teampaste/issues/new/choose) and say which tool you use: it is treated as a bug.
