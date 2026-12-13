function displayNote(text) {
    BootstrapDialog.show({
        message: $('<div style="white-space: pre-wrap">').text(text),
        buttons: [{
            label: 'Ok',
            cssClass: 'btn-primary',
            action: function (dialogItself) {
                dialogItself.close();
            }
        }]
    });
}