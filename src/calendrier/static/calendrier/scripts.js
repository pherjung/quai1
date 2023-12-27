// Connect to the WebSocket
const socket = new WebSocket("wss://" + window.location.host + "/ws/swap_day/");

// Connection opened
socket.addEventListener("open", (event) => {
  console.log("WebSocket connection opened:", event);
});

// Listen for messages
socket.addEventListener("message", (event) => {
  const data = JSON.parse(event.data)
  // Check that the date is loaded
  const cell = document.getElementById(data['message']['date'])
  if (cell) {
    if (data['message']['value'] === 'gift') {
      const inform = cell.querySelector('.container.date')
      const div = document.createElement('div');
      div.classList.add('swapped');
      const i = document.createElement('i');
      i.classList.add('fa-solid', 'fa-envelope');
      i.id = 'accepted';
      div.appendChild(i);
      inform.appendChild(div);
    } else if (data['message']['value'] === 'holiday') {
      const inform = cell.querySelector('.container.date')
      const div = document.createElement('div');
      div.classList.add('day_number');
      const i = document.createElement('i');
      i.classList.add('fa-solid', 'fa-umbrella-beach');
      div.appendChild(i);
      inform.appendChild(div);
    } else if (data['message']['value'] === 'delete') {
      const inform = cell.querySelector('#exchange')
      inform.className = "default-swap";
    } else if (data['message']['value'] === 'delete-holiday') {
      cell.querySelector('.day_number').remove();
    } else {
      const inform = cell.querySelector('#exchange')
      inform.className = data['message']['value']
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
  const button = document.querySelector('button');
  button.setAttribute('disabled', 'disabled');
  const csrftoken = getCookie('csrftoken');
  const next = document.querySelector('.calendar:last-child .month');
  fetch("/calendar/calendar?month=" + next.id, {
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
      newDiv.id = 'calendar';
      newDiv.className = 'calendar';
      document.querySelector('.parent').appendChild(newDiv);
      document.querySelector('.calendar:last-of-type').innerHTML = text;
    })
  setTimeout(function () { button.removeAttribute('disabled'); }, 2000);
  return false;
}


function changeMonth(obj) {
  var pos = obj.querySelector('#calendar_change_month');
  flatpickr.l10ns.default.firstDayOfWeek = 1;
  flatpickr(pos, {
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
  var shift = obj.querySelector("#shift");
  var class_div = shift.closest('div').className;
  const day = shift.closest('.day').className;
  var table = shift.closest('.month');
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
  if (['give', 'received', 'wish', 'gift'].includes(class_div)) {
    row_forms.className = "info hidden";
  } else {
    row_forms.className = 'info';
    var box = document.getElementById('box');
    box.className += " responsive";
    info.append(box);
    displayRelevantForm(obj);
  }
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

    document.querySelectorAll('.info')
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
      const infos = document.querySelectorAll('.info');
      const info = infos[infos.length - 1];
      const new_div = document.createElement('div');
      new_div.id = 'info';
      new_div.className = 'info';
      new_div.innerHTML = data;
      info.after(new_div);
      flatpickr.l10ns.default.firstDayOfWeek = 1;
      if (url === '/calendar/exchanges_leave') {
        const cal_forms = document.querySelectorAll('.form-control');
        for (let a = 0; a < cal_forms.length; a++) {
          cal_forms[a].flatpickr({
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

function displayBlock(obj, id) {
  var full_date = obj.id
  var shift = obj.querySelector("#shift");
  var class_div = shift.closest('div').className;
  var shift_name = shift.className;
  var now = new Date();
  // var clicked_date = new Date(full_date);
  // if (['F', 'K', ''].includes(shift_name) || clicked_date <= now ) return;
  if (['F', 'K', ''].includes(shift_name)) return;
  var connect = switchDisplay(obj);
  if (connect) {
    if (class_div === 'wish') {
      exchanges(full_date, '/calendar/wishes/');
    }
    if (class_div === 'give' || class_div === 'helping') {
      exchanges(full_date, '/calendar/helping/');
    }
    if (class_div === 'received') {
      exchanges(full_date, '/calendar/summary_received/');
    }
    gifted = shift.closest('.day').querySelector('i');
    if (gifted?.className === 'fa-solid fa-gift') {
      exchanges(full_date, '/calendar/gifts/');
    }
    var swap = shift.closest('.day').querySelector('#exchange');
    var swap_array = swap.className.split(' ');
    if (swap_array[0] != 'default-swap') {
      for (let a = 0; a < swap_array.length; a++) {
        exchanges(full_date, '/calendar/exchanges_'+swap_array[a]);
      }
    }

    var validate = shift.closest('.day').querySelector('#accepted');
    if (validate?.className === 'fa-solid fa-envelope') {
      exchanges(full_date, '/calendar/to_accept_leave');
      exchanges(full_date, '/calendar/to_accept_shift');
      exchanges(full_date, '/calendar/to_accept_tendency');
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
    var shift_class = obj.querySelector("#shift").className;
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
  var reg_leaves = /^(C|R)T*/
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
      document.getElementById("schedule3").style.display = "none";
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
      document.getElementById("schedule1").style.display = "";
      document.getElementById("schedule2").style.display = "";
      document.getElementById("schedule3").style.display = "";
      document.getElementById("start").style.display = "";
      document.getElementById("end").style.display = "";
      document.getElementById("tendency1").style.display = "none";
      document.getElementById("tendency2").style.display = "none";
      break;
    case 'tendency':
      document.getElementById("tendency1").style.display = "";
      document.getElementById("tendency2").style.display = "";
      document.getElementById("schedule1").style.display = "none";
      document.getElementById("schedule2").style.display = "none";
      document.getElementById("schedule3").style.display = "none";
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

  }

  start = document.getElementById('id_start').checked;
  end = document.getElementById('id_end').checked;

}

function from_between(name) {
  field1 = document.getElementById('id_' + name + '_hour_1').value;
  field2 = document.getElementById('id_' + name + '_hour_2').value;
  text = document.getElementById('info_' + name);
  if (field1 && field2) {
    text.innerHTML = gettext('Entre :');
  } else {
      switch(name) {
        case 'start':
          text.innerHTML = gettext('Dès :');
          break;
        case 'end':
          text.innerHTML = gettext("Jusqu'à :");
          break;
      }
  }

}

function send_mail(to, bcc, subj, msg, date) {
  mail = `mailto:${to}?bcc=${bcc}&subject=${subj}&body=${msg}`;
  var raw_url = window.location.hostname;
  var url = `http://${raw_url}/calendar?month=${date}`;
  open(mail);
  document.location.href = url;

}

function validate_tendency(data, mails, obj) {
  var to = "repartition@sbb.ch";
  var users = JSON.parse(data);
  var date1 = users[0]['date'][0];
  var date2 = users[users.length-1]['date'][0];
  var msg = gettext("Bonjour,%0D%0A%0D%0Aj'échange les dates suivantes :%0D%0A%0D%0A");
  for (let i = 0; i < users.length; i++) {
    msg = msg.concat(`${users[i]['date'][0]} : ${users[i]['date'][1]}%0D%0A`);
  }

  var subj_txt = gettext('Échange ma tendance du');
  var subj = `${subj_txt} ${date1} - ${date2}`;
  var split_date = date1.split('.');
  var back_date = `${split_date[2]}-${split_date[1]}`
  const end = gettext('Cordialement');
  msg = `${msg}%0D%0A${end}`
  send_mail(to, mails, subj, msg, back_date);

}

function validate(bcc, asker, donor, subject, asker_shift, donor_shift, obj) {
  var to = "repartition@sbb.ch";
  var date1 = obj.closest('#info').querySelector('div > .target-date > span').textContent;
  var msg1 = gettext("Bonjour,%0D%0AAprès concertation nous échangeons nos");
  const swap = gettext("assure le tour")
  switch(subject) {
    case 'leave':
      var subj_raw = gettext('Échange congé');
      var date2 = obj.closest('div').querySelector('select').value;
      var msg2 = gettext("congés comme suit :");
      var swap1 = `${date1} : ${donor} ${swap} ${asker_shift}.`
      if (date2 === '0001-01-01') {
        var subj = `${subj_raw} ${date1}`;
        var swap2 = `${donor} ne souhaite aucun congé en échange.`
      } else {
        var donor_shift = obj.closest('div').querySelector('select').textContent.split(', ')[2].replaceAll('\n', '');
        const options = {
          weekday: 'long',
          year: 'numeric',
          month: 'numeric',
          day: 'numeric',
        };
        date2 = new Date(date2);
        var subj = `${subj_raw} ${date1} - ${date2.toLocaleDateString(undefined, options)}`;
        var swap2 = `${date2.toLocaleDateString(undefined, options)} : ${asker} ${swap} ${donor_shift}.`
      }
      break;
    case 'shift':
      var subj_raw = gettext('Échange le tour du');
      var subj = `${subj_raw} ${date1}`;
      var msg2 = gettext("tour comme suit :");
      var swap1 = `${date1} : ${asker} ${swap} ${donor_shift}.`
      var swap2 = `${date1} : ${donor} ${swap} ${asker_shift}.`
      break;
  }

  const end = gettext('Cordialement');
  var msg = `${msg1} ${msg2}%0D%0A%0D%0A${swap1}%0D%0A${swap2}%0D%0A%0D%0A${end}.`;
  var split_date = date1.split('.');
  var back_date = `${split_date[2]}-${split_date[1]}`;
  send_mail(to, bcc, subj, msg, back_date);

}
