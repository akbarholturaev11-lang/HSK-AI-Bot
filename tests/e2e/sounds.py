"""Names every small sound a page plays (hsk-cues.js). A sound is one buffer, so its length says which one it was."""
LISTEN = """() => {
  window.PLAYED = []; window.STOPPED = [];
  const names = {[HSKCues.rate / 5]: 'rattle'}; // the loop is 200 ms
  Object.entries(HSKCues.score).forEach(([name, cue]) => {
    const size = HSKCues.render(cue).length;
    if (names[size]) throw new Error(name + ' is as long as ' + names[size]);
    names[size] = name;
  });
  const {start, stop} = AudioBufferSourceNode.prototype;
  AudioBufferSourceNode.prototype.start = function () { PLAYED.push(names[this.buffer.length]); return start.apply(this, arguments); };
  AudioBufferSourceNode.prototype.stop = function () { STOPPED.push(names[this.buffer.length]); return stop.apply(this, arguments); };
}"""


def listen(page):
    page.wait_for_function("window.HSKCues")
    page.evaluate(LISTEN)


def heard(page):
    return page.evaluate("PLAYED")


def wait_heard(page, *names):
    page.wait_for_function("names => JSON.stringify(PLAYED) === JSON.stringify(names)", arg=list(names))
