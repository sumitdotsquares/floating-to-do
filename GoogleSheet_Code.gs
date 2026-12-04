// Floating To-Do  <->  Google Sheet
// Ye poora code Google Sheet ke  Extensions > Apps Script  mein paste karein.

const SHEET_NAME = 'Tasks';
const HEADERS = ['ID', 'Task', 'Status', 'Created', 'Completed', 'Screenshot (PC path)'];

function getSheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(SHEET_NAME);
  if (!sh) sh = ss.insertSheet(SHEET_NAME);
  if (sh.getLastRow() === 0) {
    sh.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS])
      .setFontWeight('bold').setBackground('#2b2d38').setFontColor('#ffffff');
    sh.setFrozenRows(1);
    sh.setColumnWidth(2, 320);
  }
  return sh;
}

function out_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

// App yahan se tasks padhti hai
function doGet() {
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const sh = getSheet_();
    const last = sh.getLastRow();
    const tasks = [];
    if (last > 1) {
      const range = sh.getRange(2, 1, last - 1, HEADERS.length);
      const rows = range.getDisplayValues();
      let changed = false;
      rows.forEach(r => {
        if (!String(r[1]).trim()) return;
        if (!r[0]) { r[0] = Utilities.getUuid().slice(0, 8); changed = true; } // Sheet mein haath se daala task
        tasks.push({
          id: r[0], text: r[1],
          done: String(r[2]).trim().toLowerCase() === 'done',
          created: r[3], completed: r[4], shot: r[5]
        });
      });
      if (changed) { range.setNumberFormat('@'); range.setValues(rows); }
    }
    return out_({ ok: true, tasks: tasks, url: SpreadsheetApp.getActiveSpreadsheet().getUrl() });
  } catch (e) {
    return out_({ ok: false, error: String(e) });
  } finally {
    lock.releaseLock();
  }
}

// App yahan tasks likhti hai
function doPost(e) {
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const tasks = (JSON.parse(e.postData.contents).tasks) || [];
    const sh = getSheet_();
    const last = sh.getLastRow();
    if (last > 1) {
      const old = sh.getRange(2, 1, last - 1, HEADERS.length);
      old.clearContent();
      old.clearDataValidations();
      old.setFontLine('none').setFontColor(null);
    }
    if (tasks.length) {
      const rows = tasks.map(t => [t.id, t.text, t.done ? 'Done' : 'Pending',
                                   t.created || '', t.completed || '', t.shot || '']);
      const range = sh.getRange(2, 1, rows.length, HEADERS.length);
      range.setNumberFormat('@');
      range.setValues(rows);
      const rule = SpreadsheetApp.newDataValidation()
        .requireValueInList(['Pending', 'Done'], true).build();
      sh.getRange(2, 3, rows.length, 1).setDataValidation(rule);
      tasks.forEach((t, i) => {
        if (t.done) sh.getRange(i + 2, 1, 1, HEADERS.length).setFontLine('line-through').setFontColor('#888888');
      });
    }
    return out_({ ok: true, count: tasks.length });
  } catch (err) {
    return out_({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}
