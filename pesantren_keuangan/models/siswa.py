from odoo import api, fields, models
from odoo.exceptions import UserError

class SiswaInherit(models.Model):
    _inherit        = 'cdn.siswa'

    def action_view_pos_order(self):
        action = self.env["ir.actions.actions"]._for_xml_id("pesantren_keuangan.pos_order_action_internal")
        action['domain'] = [('partner_id', '=', self.partner_id.id)]
        action['context'] = {'partner_id': self.partner_id.id}
        return action
        
    
    pos_order_count = fields.Integer(string='POS Orders', compute='_compute_pos_order_count')

    @api.depends('partner_id')
    def _compute_pos_order_count(self):
        for siswa in self:
            siswa.pos_order_count = self.env['pos.order'].search_count([('partner_id', '=', siswa.partner_id.id)])

    # recompute saldo uang_saku
    def recompute_saldo_uang_saku(self):
        # only for user with group keuangan_manager
        if not self.env.user.has_group('pesantren_keuangan.group_keuangan_manager'):
            raise UserError("Anda tidak memiliki hak akses untuk Recompute Saldo Uang Saku. Hubungi Administrator Sistem !")
        
        for siswa in self:
            siswa.saldo_uang_saku = self.partner_id.calculate_saku()
        
