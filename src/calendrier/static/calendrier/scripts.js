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

function next_month(){
  $('button').attr('disabled', 'disabled');
  const csrftoken = getCookie('csrftoken');
  var next = $('table').last();
  $.ajax({
    type: 'POST',
    headers: {'X-CSRFToken': csrftoken},
    mode: 'same-origin',
    url: "/calendar/calendar?month="+next.attr('id'),
    success: function(data){
      $('div.parent').last().append("<div class='calendar' id='calendar'></div>")
      $('.calendar').last().html(data);
    }
  });
  setTimeout(function() {
    $('button').removeAttr('disabled');
  }, 2000);
  return false;
}

function printForms(obj) {
  var shift = obj.querySelector("#shift");
  var class_div = shift.closest('div').className;
  var table = shift.closest('table');
  var index = shift.closest('tr').rowIndex+1;
  // Insert a row with a cross
  var row_cross = table.insertRow(index);
  row_cross.className = 'info';
  col_th = document.createElement('th');
  col_th.setAttribute('colspan', '7');
  row_cross.appendChild(col_th);
  var xmark = document.getElementById('xmark');
  xmark.className += " responsive"
  table.appendChild(xmark);
  col_th.appendChild(xmark);
  // Insert a row with all forms
  var row_forms = table.insertRow(index+1);
  // Hide forms if necessary
  if (['give', 'received', 'wish', 'gift'].includes(class_div)) {
    row_forms.className = "info hidden";
  } else {
    row_forms.className = 'info';
  }

  var col_td = document.createElement('td');
  col_td.setAttribute('colspan', '7');
  row_forms.appendChild(col_td);
  var box = document.getElementById('box');
  box.className += " responsive";
  col_td.appendChild(box);
  displayRelevantForm(obj);
}

function toggleSelected(obj) {
  var div = obj.querySelector('#main');
  if (div.className === 'default') {
      div.className += ' selected'
  } else {
      div.className = 'default'
  }
}

function switchDisplay(obj) {
  //toggleSelected(obj);
  var element = document.getElementById('xmark');
  var forms = document.getElementById('box');
  if (element.className === 'xmark') {
    printForms(obj)
  } else {
    // Copy xmark outside the calendar
    element.className = 'xmark';
    forms.className = 'box';
    var box_index = element.closest('tr').rowIndex;
    var parent = document.getElementById('parent');
    // Copy cross and forms outside the calendar
    parent.append(element);
    parent.append(forms);
    // Remove all elements with the class info
    $('.info').remove();
    // Open once again if user clicked on a day.
    const date_cal = obj.className.replace(/_/g, ' ')
    const date_form = forms.querySelector('#full_date').textContent
    if (obj.localName === 'td' && date_cal != date_form) {
      printForms(obj);
    }
  }

}

function exchanges(date, url) {
  const csrftoken = getCookie('csrftoken');
  $.ajax({
    type: 'POST',
    headers: {'X-CSRFToken': csrftoken},
    mode: 'same-origin',
    data: JSON.stringify(date),
    url: url,
    success: function(data){
      $('.info').last().after("<tr id='info' class='info'></tr>");
      $('.info').last().replaceWith(data);
      if (url === '/calendar/exchanges_leave') {
        cal_forms = $('.form-control');
        for (let a = 0; a < cal_forms.length; a++) {
          $(cal_forms[a]).datepicker({
            weekStart: 1,
            multidate: true,
            format: 'yyyy-mm-dd',
            toggleActive: true
          });
          toggle_datepicker(cal_forms[a].closest('td').querySelector('#id_accept_decline_date'));
        }
      }
    }
  })
  return false;

}

function tendency(date, obj) {
  const csrftoken = getCookie('csrftoken');
  $.ajax({
    type: 'POST',
    headers: {'X-CSRFToken': csrftoken},
    mode: 'same-origin',
    data: JSON.stringify(date),
    url: '/calendar/dates_tendency/',
    success: function(data){
      $('#tendency').html(data);
    }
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
  switchDisplay(obj);
  if (class_div === 'wish') {
    exchanges(full_date, '/calendar/wishes/');
  }
  if (class_div === 'give' || class_div === 'helping') {
    exchanges(full_date, '/calendar/helping/');
  }
  if (class_div === 'received') {
    exchanges(full_date, '/calendar/summary_received/');
  }
  gifted = shift.closest('td').querySelector('i');
  if (gifted?.className === 'fa-solid fa-gift') {
    exchanges(full_date, '/calendar/gifts/');
  }
  var swap = shift.closest('td').querySelector('#exchange');
  if (swap.className === 'swap') {
    exchanges(full_date, '/calendar/exchanges_shift');
    exchanges(full_date, '/calendar/exchanges_leave');
    exchanges(full_date, '/calendar/exchanges_tendency');
  }
  if (swap.className === 'swap-shift') {
    exchanges(full_date, '/calendar/exchanges_shift');
  }
  if (swap.className === 'swap-leave') {
    exchanges(full_date, '/calendar/exchanges_leave');
  }
  if (swap.className === 'swap-tendency') {
    exchanges(full_date, '/calendar/exchanges_tendency');
  }
  var validate = shift.closest('td').querySelector('#accepted');
  if (validate?.className === 'fa-solid fa-envelope') {
    exchanges(full_date, '/calendar/to_accept_leave');
    exchanges(full_date, '/calendar/to_accept_shift');
    exchanges(full_date, '/calendar/to_accept_tendency');
  }
}

function displayRelevantForm(obj) {
  //User selected an option from the list
  if (obj?.id === 'id_request_leave') {
    var shift_class = obj.name;
    var date = obj.form.querySelector('#id_date').getAttribute('value')
  //User clicked on a date on the calendar
  } else {
    var shift_class = obj.querySelector("#shift").className;
    // Get the full date
    var full_date = obj.className.replace(/_/g, ' ');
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
  var forms = document.getElementsByTagName('form');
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
  document.getElementById(form).style.display = ""

  form = document.getElementById("id_request_leave").value
  switch(form) {
    case 'request_leave':
      document.getElementById("schedule").style.display = "none";
      document.getElementById("tendency").style.display = "none";
      break;
    case 'schedule':
      document.getElementById("schedule").style.display = "";
      document.getElementById("tendency").style.display = "none";
      break;
    case 'tendency':
      document.getElementById("tendency").style.display = "";
      document.getElementById("schedule").style.display = "none";
      tendency(date, obj);
      break;
  }

}

function toggle_datepicker(form) {
  var dates = form.value
  var attr = (dates === 'default') ? 'dates' : 'dates-hidden';
  form.closest('td').querySelector("input[name='datepicker']").id = attr;
  if (attr === 'dates-hidden') {
    form.closest('td').querySelector("input[name='datepicker']").value = '';
  }
}

function start_now(name) {
  if (document.querySelector('#id_'+name).checked == true) {
    document.getElementById(name).style.display = "block";

  } else {
    document.getElementById(name).style.display = "none";

  }

  start = document.getElementById('id_start').checked
  end = document.getElementById('id_end').checked

}

function from_between(name) {
  field1 = document.getElementById('id_' + name + '_hour_1').value
  field2 = document.getElementById('id_' + name + '_hour_2').value
  text = document.getElementById('info_' + name)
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

function send_mail(to, cc, subj, msg, date) {
  mail = `mailto:${to}?cc=${cc}&subject=${subj}&body=${msg}`;
  setTimeout(function(){
	  var raw_url = window.location.hostname;
	  var url = `https://${raw_url}/calendar?month=${date}`
	  document.location.href = mail;
	  document.location.href = url;
  }, 250);

}

function validate_tendency(data, mails, obj) {
  var to = "repartition@sbb.ch";
  var users = JSON.parse(data);
  var date1 = users[0]['date'][0];
  var date2 = users[users.length-1]['date'][0];
  var msg = gettext("Bonjour, j'échange les dates suivantes:%0D%0A%0D%0A");
  for (let i = 0; i < users.length; i++) {
    msg = msg.concat(`${users[i]['date'][0]}: ${users[i]['date'][1]}%0D%0A`);
  }

  var subj_txt = gettext('Échange ma tendance du');
  var subj = `${subj_txt} ${date1} - ${date2}`;
  var split_date = date1.split('.');
  var back_date = `${split_date[2]}-${split_date[1]}`
  send_mail(to, mails, subj, msg, back_date);

}

function validate(cc, donor, subject, obj) {
  var to = "repartition@sbb.ch";
  var date1 = obj.closest('tr').querySelector('p').textContent;
  var msg1 = gettext("Bonjour, j'échange avec");
  switch(subject) {
    case 'leave':
      var subj_raw = gettext('Échange congé');
      var date2 = obj.closest('tr').querySelector('select').value;
      var subj = `${subj_raw} ${date1} - ${date2}`;
      var msg2 = gettext("mon tour du");
      var msg3 = gettext('en échange de mon congé du');
      var msg = `${msg1} ${donor} ${msg2} ${date1} ${msg3} ${date2}`;
      break;
    case 'shift':
      var subj_raw = gettext('Échange le tour du');
      var subj = `${subj_raw} ${date1}`;
      var msg2 = gettext("mon tour du");
      var msg = `${msg1} ${donor} ${msg2} ${date1}`;
      break;
  }

  var split_date = date1.split('.');
  var back_date = `${split_date[2]}-${split_date[1]}`
  send_mail(to, cc, subj, msg, back_date);

}
