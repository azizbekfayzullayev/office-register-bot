$(function() {
    var $modal = $('.modal');
    var $closeModal = $('.close');
    var $answerForm = $('#answer-form');
    var $answerTextarea = $('#answer-text');
    var currentMessageId = null;

    // CSRF token for all AJAX requests
    var csrfToken = $('meta[name="csrf-token"]').attr('content');
    $.ajaxSetup({
        beforeSend: function(xhr, settings) {
            if (!/^(GET|HEAD|OPTIONS|TRACE)$/i.test(settings.type) && !this.crossDomain) {
                xhr.setRequestHeader("X-CSRFToken", csrfToken);
            }
        }
    });

    $closeModal.on('click', function() {
        $modal.removeClass('show');
    });

    function selectMessageCard($card) {
        if ($card.length === 0) return;
        $('.message-card').removeClass('active');
        $card.addClass('active');

        var responseMessage = $card.data('response');
        var isAnswered = responseMessage != "None" && responseMessage != null && String(responseMessage).trim() !== '';

        var replyBtnHtml = '';
        if (!isAnswered) {
            replyBtnHtml = '<button class="reply"><img src="/static/images/reply.svg" width="20" alt="" /> Javob berish</button>';
        } else {
            replyBtnHtml = '<button class="reply" disabled><img src="/static/images/reply.svg" width="20" alt="" /> Javob berilgan</button>';
        }

        var tgId = $card.data('tg-id') || '';
        var userName = ($card.data('user-name') || '').trim();
        var headerTitle = userName ? userName : (tgId ? 'TG: ' + tgId : '#' + $card.data('id'));
        var msgDate = $card.data('date') || '';
        var statusClass = isAnswered ? 'status-dot-answered' : 'status-dot-pending';
        var statusText = isAnswered ? 'Javob berilgan' : 'Javob berilmagan';
        var categoryName = $card.data('category') || '';

        $('.message-body').html(
            '<div class="user">' +
                '<div class="user_img">' + (userName ? userName.charAt(0).toUpperCase() : (tgId || $card.data('id'))) + '</div>' +
                '<div class="user_text">' +
                    '<h3>' + headerTitle + '</h3>' +
                    '<div class="message-meta">' +
                        '<span class="meta-date">' + msgDate + '</span>' +
                        (categoryName ? '<span class="meta-category">' + categoryName + '</span>' : '') +
                        '<span class="' + statusClass + '">' + statusText + '</span>' +
                    '</div>' +
                '</div>' +
            '</div>' +
            '<div class="message-content"><p>' + $card.data('message') + '</p></div>' +
            replyBtnHtml
        );

        if (isAnswered) {
            var responseAdmin = $card.data('response-admin') || '';
            var responseDate = $card.data('response-date') || '';
            $('.answer').html(
                '<div class="answer-header">' +
                    '<h4>Javob:</h4>' +
                    '<div class="answer-meta">' +
                        (responseAdmin ? '<span class="answer-admin">' + responseAdmin + '</span>' : '') +
                        (responseDate ? '<span class="answer-date">' + responseDate + '</span>' : '') +
                    '</div>' +
                '</div>' +
                '<p>' + responseMessage + '</p>'
            );
        } else {
            $('.answer').empty();
        }

        currentMessageId = $card.data('id');

        $('.reply').on('click', function() {
            if (!$(this).prop('disabled')) {
                $modal.addClass('show');
                $answerForm.attr('action', '/answer/' + currentMessageId);
                $answerTextarea.val('');
            }
        });

        // Update message index display
        var visibleCards = $('.message-card:visible');
        var idx = visibleCards.index($card) + 1;
        $('#message-index').text(idx + ' / ' + visibleCards.length);
    }

    $('.message-card').on('click', function() {
        selectMessageCard($(this));
    });

    // Next/Prev button logic
    $('#next-btn').on('click', function() {
        var $current = $('.message-card.active');
        var $visible = $('.message-card:visible');
        var idx = $visible.index($current);
        if (idx < $visible.length - 1) {
            selectMessageCard($visible.eq(idx + 1));
        }
    });
    $('#prev-btn').on('click', function() {
        var $current = $('.message-card.active');
        var $visible = $('.message-card:visible');
        var idx = $visible.index($current);
        if (idx > 0) {
            selectMessageCard($visible.eq(idx - 1));
        }
    });

    // Auto-select the first message
    selectMessageCard($('.message-card:visible').first());

    // Search functionality
    $('.search input').on('input', function() {
        var query = $(this).val().toLowerCase();
        $('.message-card').each(function() {
            var text = ($(this).data('message') || '').toString().toLowerCase();
            var name = ($(this).data('user-name') || '').toString().toLowerCase();
            var tgId = ($(this).data('tg-id') || '').toString().toLowerCase();
            $(this).toggle(text.indexOf(query) > -1 || name.indexOf(query) > -1 || tgId.indexOf(query) > -1);
        });
        var $visible = $('.message-card:visible');
        if ($visible.length > 0) {
            if (!$('.message-card.active').is(':visible')) {
                selectMessageCard($visible.first());
            }
            var idx = $visible.index($('.message-card.active')) + 1;
            $('#message-index').text(idx + ' / ' + $visible.length);
        } else {
            $('#message-index').text('0 / 0');
        }
    });

    // Real-time polling for new messages
    var lastPollTime = '';

    setInterval(function() {
        $.get('/api/messages/poll', { since: lastPollTime }, function(data) {
            if (data.counts) {
                var $sidebarItems = $('.sidebar ul li');
                $sidebarItems.eq(0).find('span').text(data.counts.all);
                $sidebarItems.eq(1).find('span').text(data.counts.answered);
                $sidebarItems.eq(2).find('span').text(data.counts.unanswered);

                if (data.new_messages && data.new_messages.length > 0) {
                    var $unansweredItem = $sidebarItems.eq(2);
                    if (!$unansweredItem.find('.notification-badge').length) {
                        $unansweredItem.find('a p').append('<span class="notification-badge">!</span>');
                    }
                }
            }

            if (data.new_messages && data.new_messages.length > 0) {
                var $cardContainer = $('#message-cards');
                data.new_messages.forEach(function(msg) {
                    if ($('.message-card[data-id="' + msg.id + '"]').length === 0) {
                        var statusClass = msg.status === 'Answered' ? 'status-answered' : 'status-pending';
                        var statusText = msg.status === 'Answered' ? 'Javob berilgan' : 'Javob berilmagan';

                        var cardHtml =
                            '<div class="message-card" data-id="' + msg.id + '" ' +
                            'data-tg-id="' + msg.tg_id + '" ' +
                            'data-user-name="' + (msg.user_name || '').replace(/"/g, '&quot;') + '" ' +
                            'data-message="' + (msg.message || '').replace(/"/g, '&quot;') + '" ' +
                            'data-date="' + msg.date + '" ' +
                            'data-status="' + msg.status + '" ' +
                            'data-response="' + (msg.response || '').replace(/"/g, '&quot;') + '">' +
                                '<h2>' + (msg.user_name || 'TG: ' + msg.tg_id) + '</h2>' +
                                '<p>' + msg.message + '</p>' +
                                '<div class="f">' +
                                    '<small>' + msg.date + '</small>' +
                                    '<span class="status ' + statusClass + '">' + statusText + '</span>' +
                                '</div>' +
                            '</div>';

                        $cardContainer.prepend(cardHtml);
                    }
                });

                $('.message-card').off('click').on('click', function() {
                    selectMessageCard($(this));
                });
            }

            lastPollTime = data.server_time;
        });
    }, 10000);

    // Answer form submission with SweetAlert2
    $answerForm.on('submit', function(e) {
        e.preventDefault();
        if (!currentMessageId) return;

        var responseText = $answerTextarea.val();
        var responseAdminId = $('[data-admin-id]').data('admin-id');

        $.ajax({
            url: '/api/messages/' + currentMessageId,
            method: 'PATCH',
            contentType: 'application/json',
            data: JSON.stringify({
                response: responseText,
                response_admin_id: responseAdminId,
                status: true
            }),
            success: function() {
                $modal.removeClass('show');
                Swal.fire({
                    icon: 'success',
                    title: 'Javob yuborildi!',
                    text: 'Sizning javobingiz muvaffaqiyatli yuborildi.',
                    confirmButtonText: 'OK'
                }).then(function() {
                    location.reload();
                });
            },
            error: function() {
                Swal.fire({
                    icon: 'error',
                    title: 'Xatolik',
                    text: 'Javob yuborishda xatolik yuz berdi.'
                });
            }
        });
    });
});
