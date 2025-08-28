from datetime import datetime

from odoo import api, fields, models


class WalletRecharge(models.TransientModel):
    _inherit        = 'wallet.recharge'

    def _get_partner_id(self):
        context = self._context
        active_id = context.get('active_id')
        model = context.get('active_model')

        partner_id = active_id
        if model == 'cdn.siswa':
            Siswa = self.env['cdn.siswa'].browse(active_id)
            partner_id = Siswa.partner_id.id
        return partner_id
    # defaults
    def _default_amount(self):
        Partner = self.env['res.partner'].browse(self._get_partner_id())
        dompet = Partner.wallet_balance
        max_wallet = self.env.user.company_id.max_wallet
        return max_wallet - dompet if dompet < max_wallet else 0

    # fields
    recharge_amount = fields.Float('Recharge Amount',required="True", default=0)
    siswa_id = fields.Many2one(comodel_name='res.partner', string='Siswa', readonly=True, default=lambda self:self._get_partner_id())
    wallet_balance = fields.Float(string='Saldo Dompet', related='siswa_id.wallet_balance', readonly=True)
    saldo_uang_saku = fields.Float(string='Saldo Uang Saku', related='siswa_id.saldo_uang_saku', readonly=True)
    def _get_recharge_type(self):
        user_groups = self.env.user.groups_id

        options = [('manual_based','Isi Dompet Manual'),('saku_based', 'Isi Berdasarkan Saldo')]
        if self.env.ref('pesantren_keuangan.group_keuangan_manager') in user_groups:
            options.extend([('koreksi','Koreksi Pengurangan Dompet Masuk ke Uang Saku')])
        return options
    
    recharge_type = fields.Selection(selection=_get_recharge_type, default='saku_based', string='Recharge Type', help="Nilai pilihan saku_based didasarkan pada selisih nilai maksimum wallet dan saldo wallet saat ini.")
    
    # recharge_type   = fields.Selection(selection=[
    #     ('manual_based','Isi Dompet Manual'),
    #     ('saku_based', 'Isi Berdasarkan Saldo'),
    #     ('koreksi','Koreksi Pengurangan Dompet Masuk ke Uang Saku'),
    # ], default='saku_based', string='Recharge Type', help="Nilai pilihan saku_based didasarkan pada selisih nilai maksimum wallet dan saldo wallet saat ini.")

    # override
    def post(self):
        # recharge_type koreksi hanya bisa dilakukan oleh group keuangan manager
        if self.recharge_type == 'koreksi' and not self.env.user.has_group('pesantren_keuangan.group_keuangan_manager'):
            raise models.ValidationError('Anda tidak memiliki hak akses untuk melakukan koreksi pengurangan uang saku.')
        
        if self.recharge_amount <= 1000 and not self.recharge_type == 'koreksi':
            raise models.ValidationError('Nilai recharge dompet harus lebih dari 1000 Rupiah.')
        
        # if koreksi then cek recharge_amount >= saldo_wallet
        if self.recharge_type == 'koreksi':
            if self.recharge_amount >= 0:
                raise models.ValidationError('Nilai Koreksi harus BERNILAI NEGATIF.')
            
            saldo_wallet = self.env['res.partner'].browse(self._get_partner_id()).wallet_balance or 0
            if -1 * self.recharge_amount > saldo_wallet:
                raise models.ValidationError('Saldo Wallet Tidak Mencukupi untuk dikoreksi sebesar Rp. ' + str(-1 * self.recharge_amount))
        
        AccountPayment = self.env['account.payment']
        Partner = self.env['res.partner'].browse(self._get_partner_id())
        
        # if not koreksi and Partner.calculate_saku() < self.recharge_amount and self.recharge_type:
        # cek jika saldo uang saku tidak cukup
        if self.saldo_uang_saku < self.recharge_amount and self.recharge_type and not self.recharge_type == 'koreksi':
            raise models.ValidationError('Saldo Uang Saku Tidak Cukup!')
        
        
        PosWalletTransaction = self.env['pos.wallet.transaction']
        date_now = datetime.strftime(datetime.now(), '%Y-%m-%d')
        timestamp = fields.Datetime.now()

        payment_create = AccountPayment.sudo().create({
            'name' : self.env['ir.sequence'].with_context(ir_sequence_date=date_now).next_by_code('account.payment.customer.invoice'),
            'payment_type' : "inbound",
            'amount' : self.recharge_amount if self.recharge_type != 'koreksi' else -1 * self.recharge_amount,
            'ref' : "Wallet Recharge",
            'date' : datetime.now().date(),
            'journal_id' : self.journal_id.id,
            'payment_method_id': 1,
            'partner_type': 'customer',
            'partner_id': Partner.id,
        })
        payment_create.action_post() # Confirm Account Payment

        # pos_wallet_transaction data
        value = {
            'wallet_type' : 'credit',
            'reference' : 'manual',
	        'amount' : self.recharge_amount,
	        'partner_id': Partner.id,
	        'currency_id' : Partner.property_product_pricelist.currency_id.id,
        }
        PosWalletTransaction.sudo().create(value)

        Partner.write({'wallet_balance': Partner.calculate_wallet() })

        if self.recharge_type in ['saku_based', 'manual_based']:
            UangSaku = self.env['cdn.uang_saku'].sudo()
            UangSaku.create({
                'tgl_transaksi': timestamp,
                'siswa_id': Partner.id,
                'jns_transaksi': 'keluar',
                'amount_out': self.recharge_amount,
                'validasi_id': self.env.user.id,
                'validasi_time': timestamp,
                'keterangan': 'Wallet Recharge',
                'state': 'confirm',
            })
            Partner.write({
                'saldo_uang_saku': Partner.calculate_saku(),
            })
        elif self.recharge_type == 'koreksi':
            UangSaku = self.env['cdn.uang_saku'].sudo()
            UangSaku.create({
                'tgl_transaksi': timestamp,
                'siswa_id': Partner.id,
                'jns_transaksi': 'masuk',
                'amount_in': self.recharge_amount * -1,
                'validasi_id': self.env.user.id,
                'validasi_time': timestamp,
                'keterangan': 'Wallet Koreksi',
                'state': 'confirm',
            })
            Partner.write({
                'saldo_uang_saku': Partner.calculate_saku(),
            })
                
        return

    # onchange
    @api.onchange('recharge_amount')
    def _onchange_recharge_amount(self):
        if self.recharge_type == 'saku_based' and self.recharge_amount > self.env.user.company_id.max_wallet:
            return {
                'warning': {
                    'title': 'Warning', 
                    'message': 'Pengisian saldo dompet melebihi batas maksimal dompet, batas maksimal dompet adalah Rp. ' + str(self.env.user.company_id.max_wallet)
                },
                'value': {
                    'recharge_amount': self._default_amount()
                },
            }
    
    @api.onchange('recharge_type')
    def _onchange_recharge_type(self):
        if self.recharge_type == 'saku_based':
            self.recharge_amount = self._default_amount()
        else:
            self.recharge_amount = 0
