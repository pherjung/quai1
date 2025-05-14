// Connect to the WebSocket
const socket = new WebSocket("wss://" + window.location.host + "/ws/swap_day/");

// Connection opened
socket.addEventListener("open", (event) => {
  console.log("WebSocket connection opened:", event);
});

function appendIcon(div_class, icon_name) {
  const div = document.createElement('div');
  div.classList.add(div_class);
  const i = document.createElement('i');
  i.classList.add('fa-solid', icon_name);
  i.id = 'accepted';
  div.appendChild(i);
  return div;
}

// Listen for messages
socket.addEventListener("message", (event) => {
  const data = JSON.parse(event.data)
  // Check that the date is loaded
  const cell = document.getElementById(data['message']['date'])
  const date = cell.id;
  if (cell) {
    if (data['message']['value'] === 'gift') {
      const div_top = cell.querySelector('.container.date');
      const middle_cell = cell.querySelector('.middle');
      middle_cell.classList.replace('wish', 'wish_accepted');
      // Donor found. Allow Asker to close his wish
      if (div_top.querySelector('.swapped') === null) {
        const div = appendIcon('top-icon', 'fa-envelope');
        div_top.querySelector('.sync').before(div);
      }
    }
    else if (data['message']['value'] === 'holiday') {
      const div_top = cell.querySelector('.container.date');
      const div = appendIcon('day_number', 'fa-train-tram');
      div_top.appendChild(div);
    }
    // Wish deleted
    else if (data['message']['value'] === 'delete') {
      const div_top = cell.querySelector('.container.date');
      const icon_top = div_top.querySelector('.top_icon');
      if (icon_top) {div_top.removeChild(icon_top);}
      const div_bottom = cell.querySelector(`#exchange_${date}`);
      // here
      const icon_bottom = div_bottom.querySelector('.icon');
      if (icon_bottom) {icon_bottom.remove();}
      div_bottom.querySelector('.exchange-inform > div').className = "default-swap";
    }
    // Gifted leave removed
    else if (data['message']['value'] === 'delete-holiday') {
      cell.querySelector('.day_number').remove();
    }
    // Inform donor he can help
    else {
      const div_bottom = cell.querySelector(`#exchange_${date} > div > div`);
      div_bottom.className = data['message']['value'];
      const div = appendIcon('icon', 'fa-arrow-right-arrow-left');
      div_bottom.appendChild(div);
    }
  }
});

// Connection closed
socket.addEventListener("close", (event) => {
  console.log("WebSocket connection closed:", event);
});

// Connection error
socket.addEventListener("error", (event) => {
  console.log("WebSocket error:", event);
});

function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

function next_month() {
  const button = document.querySelector('#button');
  button.setAttribute('disabled', 'disabled');
  const next = document.getElementsByClassName('calendar');
  const last_calendar = next[next.length-1].querySelector('.month').id
  one_month(last_calendar).then(month=>one_month(month))
  setTimeout(function () { button.removeAttribute('disabled'); }, 2000);
}

function one_month(month) {
  const csrftoken = getCookie('csrftoken');
  return fetch("/calendar/calendar?month=" + month, {
    method: 'POST',
    headers: {
      'X-CSRFToken': csrftoken,
      'Content-Type': 'application/json',
    },
    credentials: 'same-origin',
  })
    .then((response) => response.text())
    .then((text) => {
      const newDiv = document.createElement('div');
      newDiv.className = 'calendar';
      newDiv.innerHTML = text;
      document.querySelector('.parent').appendChild(newDiv);
      return newDiv.querySelector('.month').id
    })
}


function changeMonth(obj) {
  var pos = obj.querySelector('#calendar_change_month');
  const span = obj.querySelector('.datepicker');
  const lang = navigator.language.split('-')[0];
  flatpickr.l10ns.default.firstDayOfWeek = 1;
  span.flatpickr({
    'locale': lang,
    'disableMobile': "true",
    plugins: [
      new monthSelectPlugin({
        shorthand: true,
        dateFormat: "Y-m",
        altFormat: "Y-m",
      })
    ],
    onChange: function(selectedDates, dateStr) {
      const raw_url = window.location.hostname;
      const url = `http://${raw_url}/calendar?month=${dateStr}`;
      document.location.href = url;
    },
  }).open();
}


function printForms(obj) {
  var shift = obj.querySelector("span");
  var class_div = shift.closest('div').className;
  const day = shift.closest('.day').className;
  var index = shift.closest('.week');
  // Insert a row with a cross
  index.insertAdjacentHTML("afterend", "<div class='info'></div>");
  const info = document.querySelector('.info');
  info.id = day;
  var xmark = document.getElementById('xmark');
  xmark.className += " responsive";
  // Insert a row with all forms
  info.append(xmark);
  const row_forms = document.createElement('div');
  // Hide forms if necessary
  row_forms.className = 'info';
  var box = document.getElementById('box');
  box.className += " responsive";
  const details = box.querySelector('details');
  if ( !(['middle helping', 'middle wish'].includes(class_div))) {
    details.setAttribute("open", "");
  } else {
    details.removeAttribute("open");
  }

  if (['middle default give', 'middle default gift'].includes(class_div)) {
    details.className = "detail-form hidden";
  } else {
    details.className = "detail-form";
  }

  info.append(box);
  displayRelevantForm(obj);
}

function toggleSelected(obj) {
  var div = obj.querySelector('#main');
  if (div.className === 'default') {
    div.className += ' selected';
  } else {
    div.className = 'default';
  }
}

function switchDisplay(obj) {
  //toggleSelected(obj);
  var element = document.getElementById('xmark');
  var forms = document.getElementById('box');
  var connection = false;
  if (element.className === 'xmark') {
    printForms(obj);
    connection = true;
  } else {
    // Copy xmark outside the calendar
    element.className = 'xmark';
    forms.className = 'box';
    var parent = document.getElementById('parent');
    // Copy cross and forms outside the calendar
    parent.append(element);
    parent.append(forms);
    // Open once again if user clicked on another day.
    var date_cal = obj.className;
    const date_form = document.getElementById(date_cal);
    // Remove all elements with the class info
    const infos = document.querySelectorAll('.info');
    infos.forEach(element => {
      element.remove();
    });

    if (obj.localName === 'div' && date_cal != date_form?.id) {
      printForms(obj);
      connection = true;
    }
  }
  return connection;

}

function exchanges(date, url) {
  const csrftoken = getCookie('csrftoken');
  fetch(url, {
    method: 'POST',
    headers: {
      'X-CSRFToken': csrftoken,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(date),
    credentials: 'same-origin',
  })
    .then((response) => response.text())
    .then((data) => {
      // Select div.info with the xmark
      var infos = document.querySelectorAll('.info');
      var info = infos[0];
      var new_div = document.createElement('div');
      new_div.className = 'info';
      new_div.innerHTML = data;
      info.after(new_div);
      const lang = navigator.language.split('-')[0];
      flatpickr.l10ns.default.firstDayOfWeek = 1;
      if (url === '/calendar/exchanges_leave') {
        const cal_forms = document.querySelectorAll('.form-control');
        for (let a = 0; a < cal_forms.length; a++) {
          cal_forms[a].flatpickr({
            'locale': lang,
            // minDate: "today",
            mode: "multiple",
            dateFormat: 'Y-m-d',
          });
          toggle_datepicker(cal_forms[a].closest('div').querySelector('#id_accept_decline_date'));
        }
      }
    })
  return false;

}

function tendency(date, obj) {
  const csrftoken = getCookie('csrftoken');
  fetch('/calendar/dates_tendency/', {
    method: 'POST',
    headers: {
      'X-CSRFToken': csrftoken,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(date),
    credentials: 'same-origin',
  })
    .then((response) => response.text())
    .then((data) => {
      var dom = new DOMParser().parseFromString(data, 'text/html');
      var td1 = dom.querySelector('#tendency1');
      var td2 = dom.querySelector('#tendency2');
      document.querySelector('#tendency1').replaceWith(td1);
      document.querySelector('#tendency2').replaceWith(td2);
    })
  return false;

}

function modify_wish(event, obj, wish) {
  event.preventDefault();
  const csrftoken = getCookie('csrftoken');
  const formData = new FormData(obj);
  const data = new URLSearchParams();
  for (const pair of formData) {
    data.append(pair[0], pair[1]);
  }
  fetch('/calendar/update-' + wish, {
    headers: {
      'X-CSRFToken': csrftoken,
    },
    method: 'POST',
    body: data,
    credentials: 'same-origin',
  })
    .then((response) => response.text())
    .then((data) => {
      const info = obj.closest('.info');
      info.innerHTML = data;
      if (wish == 'shift/') {
        start_now('start_modify');
        from_between('start_modify');
        start_now('end_modify');
        from_between('end_modify');
      }
      if (wish == 'accepted-leave/') {
        const input_field = document.querySelector('.form-control');
        const lang = navigator.language.split('-')[0];
        flatpickr.l10ns.default.firstDayOfWeek = 1;
        input_field.flatpickr({
          'locale': lang,
          // minDate: "today",
          mode: "multiple",
          dateFormat: 'Y-m-d',
        })
      }
  })
  }

function displayBlock(obj, id) {
  var full_date = obj.id
  var shift = obj.querySelector("span");
  var class_div = shift.closest('div').className;
  var shift_name = shift.className;
  var now = new Date();
  // var clicked_date = new Date(full_date);
  // if (['F', 'K', ''].includes(shift_name) || clicked_date <= now ) return;
  if (['K', ''].includes(shift_name)) return;
  var connect = switchDisplay(obj);
  var class_div_array = class_div.split(' ');
  if (connect) {
    // Asker's wishes. Potential and accepted support
    if (class_div_array.includes('wish') || class_div_array.includes('wish_accepted')) {
      exchanges(full_date, '/calendar/wishes/');
    }
    // Accepted help
    if (class_div_array.includes('give') || class_div_array.includes('helping')) {
      exchanges(full_date, '/calendar/helping/');
    }
    // Asker side, choosen help
    if (class_div_array.includes('received')) {
      exchanges(full_date, '/calendar/summary_received/');
    }
    if (class_div_array.includes('gift')) {
      exchanges(full_date, '/calendar/gifts/');
    }
    // Donor may help
    var swap = shift.closest('.day').querySelector(`#exchange_${full_date} > div > div`);
    var swap_array = swap.className.split(' ');
    if (swap_array[0] != 'default-swap') {
      for (let a = 0; a < swap_array.length; a++) {
        // don't applay for help_accepted or help_confirmed
        if (swap_array[a][0] != 'h') {
          exchanges(full_date, '/calendar/exchanges_'+swap_array[a]);
        }
      }
    }
  }
}

function displayRelevantForm(obj) {
  //User selected an option from the list
  if (obj?.id === 'id_request_leave') {
    var shift_class = obj.name;
    var date = obj.form.querySelector('#id_date').getAttribute('value');
  //User clicked on a date on the calendar
  } else {
    var shift_class = obj.querySelector("span").className;
    // Get the full date
    var full_date = obj.className.replace(/_/g, ' ');
    var full_date = full_date.replace('day ', '');
    var date = obj.id;
    // Set the full date
    document.getElementById("full_date").innerHTML = full_date;
    var dates = document.getElementsByName('date');
    // Set date to all forms (ask for a leave or for a swap)
    for (let u = 0; u < dates.length; u++) {
      dates[u].setAttribute('value', obj.id);
    }
  }

  // Choose right form
  var forms = document.getElementsByClassName('form');
  var reg_leaves = /(^(C|R)T.*)|^(F.*)|(.*TZT.*)/
  if (reg_leaves.test(shift_class)) {
    var form = 'leave_form';
  } else {
    var form = 'shift_form';
  }

  //Set type=hidden to all children
  for (let i = 0; i < forms.length; i++) {
    forms[i].style.display = "none";
  }
  //Display relevant form
  document.getElementById(form).style.display = "";

  form = document.getElementById("id_request_leave").value;
  switch(form) {
    case 'request_leave':
      document.getElementById("schedule1").style.display = "none";
      document.getElementById("schedule2").style.display = "none";
      document.getElementById("shift_content").style.display = "none";
      document.getElementById("start").style.display = "none";
      document.getElementById("end").style.display = "none";
      document.querySelector('#id_start').checked = false;
      document.querySelector('#id_start_hour_1').value = null;
      document.querySelector('#id_start_hour_2').value = null;
      document.querySelector('#info_start').innerText = null;
      document.querySelector('#id_end').checked = false;
      document.querySelector('#id_end_hour_1').value = null;
      document.querySelector('#id_end_hour_2').value = null;
      document.querySelector('#info_end').innerText = null;
      document.getElementById("tendency1").style.display = "none";
      document.getElementById("tendency2").style.display = "none";
      break;
    case 'schedule':
      document.getElementById("shift_content").style.display = "none";
      document.getElementById("schedule1").style.display = "";
      document.getElementById("schedule2").style.display = "";
      document.getElementById("start").style.display = "";
      document.getElementById("end").style.display = "";
      document.getElementById("tendency1").style.display = "none";
      document.getElementById("tendency2").style.display = "none";
      break;
    case 'schedule_content':
      document.getElementById("shift_content").style.display = "";
      document.getElementById("schedule1").style.display = "none";
      document.getElementById("schedule2").style.display = "none";
      document.getElementById("start").style.display = "none";
      document.getElementById("end").style.display = "none";
      document.getElementById("tendency1").style.display = "none";
      document.getElementById("tendency2").style.display = "none";
      break;
    case 'tendency':
      document.getElementById("tendency1").style.display = "";
      document.getElementById("tendency2").style.display = "";
      document.getElementById("shift_content").style.display = "none";
      document.getElementById("schedule1").style.display = "none";
      document.getElementById("schedule2").style.display = "none";
      document.getElementById("start").style.display = "none";
      document.getElementById("end").style.display = "none";
      document.querySelector('#id_start').checked = false;
      document.querySelector('#id_start_hour_1').value = null;
      document.querySelector('#id_start_hour_2').value = null;
      document.querySelector('#info_start').innerText = null;
      document.querySelector('#id_end').checked = false;
      document.querySelector('#id_end_hour_1').value = null;
      document.querySelector('#id_end_hour_2').value = null;
      document.querySelector('#info_end').innerText = null;
      tendency(date, obj);
      break;
  }

}

function toggle_datepicker(form) {
  var dates = form.value;
  var attr = (dates === 'default') ? 'dates' : 'dates-hidden';
  form.closest('div').querySelector("input[name='datepicker']").id = attr;
  if (attr === 'dates-hidden') {
    form.closest('div').querySelector("input[name='datepicker']").value = '';
  }
}

function start_now(name) {
  if (document.querySelector('#id_'+name).checked == true) {
    document.getElementById(name).style.display = "block";

  } else {
    document.getElementById(name).style.display = "none";
    const text = document.getElementById('info_' + name);
    text.innerText = '';
    const field1 = document.getElementById('id_' + name + '_hour_1').value = '';
    const field2 = document.getElementById('id_' + name + '_hour_2').value = '';

  }
}

function from_between(name) {
  field1 = document.getElementById('id_' + name + '_hour_1').value;
  field2 = document.getElementById('id_' + name + '_hour_2').value;
  text = document.getElementById('info_' + name);
  if (field1 && field2) {
    text.innerHTML = gettext('Entre :');
  }
  else if (field1 || field2) {
    switch(name) {
      case 'start':
      case 'start_modify':
        text.innerHTML = gettext('Dès :');
        break;
      case 'end':
      case 'end_modify':
        text.innerHTML = gettext("Jusqu'à :");
        break;
    }
  }

}

function send_mail(to, bcc, subj, msg, date) {
  mail = `mailto:${to}?bcc=${bcc}&subject=${subj}&body=${msg}`;
  var raw_url = window.location.hostname;
  const back_date = `${date.getFullYear()}-${date.getMonth()+1}`;
  var url = `http://${raw_url}/calendar?month=${back_date}`;
  open(mail);
  document.location.href = url;

}

function string_to_date(date) {
  const [date_year, date_month, date_day] = date.split('-');
  const date_month_int = Number(date_month);
  return new Date(date_year, date_month_int-1, date_day);

}

function validate_tendency(short_term_to, long_term_to, data, mails, obj) {
  const today = new Date();
  const thirty_days  = new Date(today.setTime(today.getTime() + 30 * 86400000));
  var users = JSON.parse(data);
  const date1 = string_to_date(users[0]['date'][0]);
  const date2 = string_to_date(users[users.length-1]['date'][0]);
  const options_subj = {
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
  };
  const options = {
    weekday: 'long',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
  };
  const compare_date = Math.min(date1.getTime(), date2.getTime());
  const to = compare_date <= thirty_days.getTime() ? short_term_to : long_term_to;
  var msg = gettext("Bonjour,%0D%0A%0D%0Aj'échange les dates suivantes :%0D%0A%0D%0A");
  for (let i = 0; i < users.length; i++) {
    var values = users[i]['date'];
    var date_user = string_to_date(values[0]);
    var date_user_str = date_user.toLocaleDateString(undefined, options);
    msg = msg.concat(`${date_user_str} : ${values[1]} assure le tour ${values[3]}%0D%0A`);
    msg = msg.concat(`J'assure le tour ${values[2]}%0D%0A%0D%0A`);
  }

  var subj_txt = gettext('Échange ma tendance du');
  var subj = `${subj_txt} ${date1.toLocaleDateString(undefined, options_subj)} au ${date2.toLocaleDateString(undefined, options_subj)}`;
  const end = gettext('Cordialement');
  msg = `${msg}${end}`
  send_mail(to, mails, subj, msg, date1);

}

function validate(short_term_to, long_term_to, bcc, asker, donor, subject, asker_shift, donor_shift, obj) {
  const today = new Date();
  const thirty_days  = new Date(today.getTime() + 30 * 86400000);
  const date1 = string_to_date(obj.closest('form').querySelector('#id_date').value);
  const options_subj = {
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
  };
  const options = {
    weekday: 'long',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
  };
  const date1_subj_str = date1.toLocaleDateString(undefined, options_subj);
  const date1_str = date1.toLocaleDateString(undefined, options);
  var msg1 = gettext("Bonjour,%0D%0AAprès concertation nous échangeons nos");
  const swap = gettext("assure le tour")
  switch(subject) {
    case 'leave':
      var subj_raw = gettext('Échange congé');
      const date2_str_raw = obj.closest('div').querySelector('select').value;
      const date2 = string_to_date(obj.closest('div').querySelector('select').value);
      const date2_subj_str = date2.toLocaleDateString(undefined, options_subj);
      const date2_str = date2.toLocaleDateString(undefined, options)
      var msg2 = gettext("congés comme suit :");
      var swap1 = `${date1_str} : ${donor} ${swap} ${asker_shift}.`
      // Hacky way to define that a user doesn't want a leave back
      if (date2_str_raw === '0001-01-01') {
        var subj = `${subj_raw} ${date1_subj_str}`;
        var swap2 = `${donor} ne souhaite aucun congé en échange.`
      } else {
        var donor_shift_idx = obj.closest('div').querySelector('select').selectedIndex;
        var donor_shift = obj.closest('div').querySelector('select').options[donor_shift_idx].text.split(' ')[2];
        var subj = `${subj_raw} ${date1_subj_str} - ${date2_subj_str}`;
        var swap2 = `${date2_str} : ${asker} ${swap} ${donor_shift}.`
      }
      // Find smallest date
      var compare_date = Math.min(date1.getTime(), date2.getTime());
      break;
    case 'shift':
      var compare_date = date1.getTime();
      var subj_raw = gettext('Échange le tour du');
      var subj = `${subj_raw} ${date1_subj_str}`;
      var msg2 = gettext("tour comme suit :");
      var swap1 = `${date1_str} : ${asker} ${swap} ${donor_shift}.`
      var swap2 = `${date1_str} : ${donor} ${swap} ${asker_shift}.`
      break;
  }

  const to = compare_date <= thirty_days.getTime() ? short_term_to : long_term_to;
  const end = gettext('Cordialement');
  var msg = `${msg1} ${msg2}%0D%0A%0D%0A${swap1}%0D%0A${swap2}%0D%0A%0D%0A${end}.`;
  send_mail(to, bcc, subj, msg, date1);

}
