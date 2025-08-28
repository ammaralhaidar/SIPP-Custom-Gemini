from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

class Perijinan(models.Model):
    _name = 'cdn.perijinan'
    _description = 'Data Perijinan Santri'
    _inherit = ['mail.thread']

    name = fields.Char(string='Name', readonly=True)

    tgl_ijin = fields.Date(string='Tanggal Ijin', required=True,
        states={
            'Draft': [('readonly', False)],
            'Check': [('readonly', True)],
            'Approved': [('readonly', True)],
            'Rejected': [('readonly', True)],
            'Permission': [('readonly', True)],
            'Return': [('readonly', True)],
        }, default=fields.Date.context_today)
    tgl_kembali = fields.Date(string='Tanggal Kembali', required=True,
        states={
            'Draft': [('readonly', False)],
            'Check': [('readonly', False)],
            'Approved': [('readonly', True)],
            'Rejected': [('readonly', True)],
            'Permission': [('readonly', True)],
            'Return': [('readonly', True)],
        })
    waktu_keluar = fields.Datetime(string='Waktu Keluar', readonly=True)
    waktu_kembali = fields.Datetime(string='Waktu Kembali', readonly=True)

    penjemput = fields.Char(string='Penjemput', required=True,
        states={
            'Draft': [('readonly', False)],
            'Check': [('readonly', False)],
            'Approved': [('readonly', True)],
            'Rejected': [('readonly', True)],
            'Permission': [('readonly', True)],
            'Return': [('readonly', True)],
        })
    
    jam_penjemputan = fields.Char(string='Jam Penjemputan', required=True,
                                   help="Gunakan format HH:MM, contoh: 09:30 atau 16:00")

    siswa_id = fields.Many2one('cdn.siswa', string='Siswa', required=True,
        states={
            'Draft': [('readonly', False)],
            'Check': [('readonly', True)],
            'Approved': [('readonly', True)],
            'Rejected': [('readonly', True)],
            'Permission': [('readonly', True)],
            'Return': [('readonly', True)],
        })
    kelas_id = fields.Many2one('cdn.ruang_kelas', string='Kelas',related='siswa_id.ruang_kelas_id', readonly=True)
    kamar_id = fields.Many2one('cdn.kamar_santri', string='Kamar', related='siswa_id.kamar_id', readonly=True)
    halaqoh_id = fields.Many2one('cdn.halaqoh', string='Halaqoh', related='siswa_id.halaqoh_id', readonly=True)
    musyrif_id = fields.Many2one('hr.employee', string='Musyrif', related='siswa_id.musyrif_id', readonly=True)
    
    catatan = fields.Text(string='Catatan',
        states={
            'Draft': [('readonly', False)],
            'Check': [('readonly', False)],
            'Approved': [('readonly', True)],
            'Rejected': [('readonly', True)],
            'Permission': [('readonly', True)],
            'Return': [('readonly', True)],
        })
    keperluan = fields.Text(string='Keperluan', required=True,
        states={
            'Draft': [('readonly', False)],
            'Check': [('readonly', False)],
            'Approved': [('readonly', True)],
            'Rejected': [('readonly', True)],
            'Permission': [('readonly', True)],
            'Return': [('readonly', True)],
        })
    lama_ijin = fields.Integer(string='Lama Ijin', readonly=True, compute='_compute_lama_ijin', store=True)

    lama_ijin_display = fields.Char(string='Lama Ijin', compute='_compute_lama_ijin_display')

    jatuh_tempo = fields.Integer(string='Terlambat (hari)', readonly=True, compute='_compute_jatuh_tempo', store=True)
    cek_terlambat = fields.Boolean(string='Cek Terlambat', default=False, compute='_compute_jatuh_tempo', store=True)

    state = fields.Selection([
        ('Draft', 'Pengajuan'),
        ('Check', 'Diperiksa'),
        ('Approved', 'Disetujui'),
        ('Rejected', 'Ditolak'),
        ('Permission', 'Ijin Keluar'),
        ('Return', 'Kembali'),
    ], string='Status', default='Draft',
        track_visibility='onchange')

    @api.depends('tgl_ijin', 'tgl_kembali')
    def _compute_lama_ijin(self):
        for record in self:
            if record.tgl_ijin and record.tgl_kembali:
                record.lama_ijin = (record.tgl_kembali - record.tgl_ijin).days

    @api.depends('waktu_kembali')
    def _compute_jatuh_tempo(self):
        print('compute jatuh tempo')
        for record in self:
            if record.waktu_kembali:
                kembali = record.waktu_kembali.date()
                print('waktu kembali')
                print(record.tgl_kembali,kembali,(kembali - record.tgl_kembali).days)
                if record.tgl_kembali < kembali:
                    record.jatuh_tempo = (kembali- record.tgl_kembali).days
                else:
                    record.jatuh_tempo = 0

                record.cek_terlambat = True if record.jatuh_tempo > 0 else False
    
    def action_checked(self):
        self.state = 'Check'
    def action_approved(self):
        self.state = 'Approved'
    def action_rejected(self):
        self.state = 'Rejected'
    def action_permission(self):
        self.state = 'Permission'
        self.waktu_keluar = fields.Datetime.now()
    def action_return(self):
        self.state = 'Return'
        self.waktu_kembali = fields.Datetime.now()

    def _format_jam_input(self, jam_string):
        """
        Fungsi helper untuk mengubah berbagai format input jam menjadi HH:MM,
        sekaligus melakukan validasi.
        """
        if not jam_string:
            return ""
        
        jam_str = str(jam_string).replace(',', ':').replace('.', ':')
        
        hour = 0
        minute = 0

        try:
            if ':' in jam_str: # Format: 09:30
                parts = jam_str.split(':')
                if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                    raise ValueError()
                hour = int(parts[0])
                minute = int(parts[1])

            elif '.' in jam_str: # Format: 9.30 atau 9.5
                parts = jam_str.split('.')
                if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                    raise ValueError()
                hour = int(parts[0])
                # Mengubah desimal menjadi menit. Contoh: 0.30 -> 18 menit, 0.5 -> 30 menit
                minute_fraction = float('0.' + parts[1])
                minute = int(round(minute_fraction * 60))

            else: # Format: 9 atau 14
                if not jam_str.isdigit():
                    raise ValueError()
                hour = int(jam_str)
                minute = 0
        
        except ValueError:
            raise UserError("Format Jam Penjemputan tidak bisa dipahami. Gunakan format seperti '09:30'.")

        # Setelah parsing berhasil, periksa rentang nilainya
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise UserError("Nilai jam Penjemputan (0-23) atau menit (0-59) tidak valid.")

        # Kembalikan format standar "HH:MM"
        return f"{hour:02d}:{minute:02d}"

    @api.model
    def create(self, vals):
        # Mencegat dan memperbaiki 'jam_penjemputan' saat record baru dibuat
        if vals.get('jam_penjemputan'):
            vals['jam_penjemputan'] = self._format_jam_input(vals['jam_penjemputan'])
        
        if not vals.get('name'):
             vals['name'] = self.env['ir.sequence'].next_by_code('cdn.perijinan')
        return super(Perijinan, self).create(vals)

    def write(self, vals):
        # Mencegat dan memperbaiki 'jam_penjemputan' saat record diedit
        if vals.get('jam_penjemputan'):
            vals['jam_penjemputan'] = self._format_jam_input(vals['jam_penjemputan'])
        
        return super(Perijinan, self).write(vals)    


    @api.model
    def create(self, vals):
        vals['name'] = self.env['ir.sequence'].next_by_code('cdn.perijinan')
        return super(Perijinan, self).create(vals)
    
    @api.depends('lama_ijin')
    def _compute_lama_ijin_display(self):
        for rec in self:
            if rec.lama_ijin > 0:
                rec.lama_ijin_display = f"{rec.lama_ijin} Hari"
            else:
                rec.lama_ijin_display = "0 Hari"
    
