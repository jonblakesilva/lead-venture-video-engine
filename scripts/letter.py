"""Typeset a direct-response sequence with a shared baseline and contrast checks."""
from PIL import ImageColor, ImageDraw

def brightness(color):
    channels = [v / 255 for v in ImageColor.getrgb(color)]
    return sum(k * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
               for k, v in zip((.2126, .7152, .0722), channels))

def readable(bg, ink):
    def ratio(color):
        a, b = sorted([brightness(bg), brightness(color)])
        return (b + .05) / (a + .05)
    return ink if ratio(ink) >= 4.5 else max(['black', 'white'], key=ratio)

def letter(im, brand, slide, index, count, fit, font):
    colors = brand['colors']
    dark, accent = colors['background'], colors['accent']
    bg = accent if index == count-1 else colors.get('paper','#fff9e9') if index % 2 else dark
    ink = readable(bg, colors['foreground'] if bg == dark else dark)
    highlight = readable(bg, accent if bg == dark else colors.get('onPaper',dark))
    draw = ImageDraw.Draw(im)
    draw.rectangle((0,0,1080,1350), fill=bg)
    def block(text, y, height, size, color, width=900):
        face, lines, step = fit(draw, text, width, height, size)
        if face.size < min(size, 40):
            raise ValueError('Shorten copy for phone readability')
        for i, line in enumerate(lines):
            draw.text((90,y+i*step), line, color, font=face, anchor='lt')
    block(brand['name'].upper(), 80, 65, 32, ink, 700)
    draw.text((985,80), f'{index+1:02} / {count:02}', ink, font=font(32), anchor='rt')
    draw.line((90,151,990,151), ink, 3)
    # Offset concentric arcs form a folded corner.
    for r in range(50,270,22):
        draw.arc((1080-r,160-r,1080+r,160+r), 90,180,highlight,6)
    block(slide.get('tag','FIELD NOTES'), 300, 85, 31, highlight, 550)
    block(slide['headline'], 455, 430, 134, ink)
    block(slide.get('body',''), 900, 260, 49, ink)
    for j in range(count):
        x = 90 + 640*j//count
        draw.rectangle((x,1234,x+640//count-10,1242 if j<=index else 1235),highlight if j<=index else ink)
    if index == count-1:
        return  # nothing left to swipe to
    draw.line((823,1238,989,1238),ink,8)
    draw.line([(950,1200),(989,1238),(950,1276)],ink,8)
