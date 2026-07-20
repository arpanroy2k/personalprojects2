import os
import pandas as pd
from fpdf import FPDF
from dotenv import load_dotenv

def parse_ais_document():
    """
    Simulates parsing an AIS or Form 26AS document.
    Includes new capital gains, dividend, and mutual fund streams.
    """
    return {
        'salary_income': 850000,
        'savings_bank_interest': 18000,
        'fixed_deposit_interest': 42000,
        'other_interest': 5500,
        'dividends': 35000,              # Taxable at slab rates
        'mutual_fund_income': 15000,     # Non-capital gain MF income (taxable at slab rates)
        'stcg_equity': 80000,            # Taxable at 20% flat (Sec 111A)
        'ltcg_equity': 250000            # Taxable at 12.5% above 1.25L (Sec 112A)
    }

def compute_tax():
    # Load configuration and toggle flags
    load_dotenv()
    regime = os.getenv('TAX_REGIME', 'NEW').upper()
    
    # Fetch AIS data
    ais_data = parse_ais_document()
    
    # Fetch custom income attributes from .env
    custom_honorarium = float(os.getenv('CUSTOM_INCOME_HONORARIUM', 0))
    custom_other_income = float(os.getenv('CUSTOM_OTHER_INCOME', 0))
    
    # Fetch deductions
    deduction_80c = float(os.getenv('DEDUCTION_80C', 0))
    deduction_80d = float(os.getenv('DEDUCTION_80D', 0))
    
    # 1. Aggregate Normal Slab Income
    gross_salary_honorarium = ais_data['salary_income'] + custom_honorarium
    total_interest = (ais_data['savings_bank_interest'] + 
                      ais_data['fixed_deposit_interest'] + 
                      ais_data['other_interest'])
    other_sources = ais_data['dividends'] + ais_data['mutual_fund_income'] + custom_other_income
                      
    slab_gross_income = gross_salary_honorarium + total_interest + other_sources
    
    # 2. Capital Gains
    stcg = ais_data['stcg_equity']
    ltcg = ais_data['ltcg_equity']
    
    gross_total_income = slab_gross_income + stcg + ltcg
    
    steps = []
    steps.append(("Gross Salary & Honorarium", gross_salary_honorarium))
    steps.append(("Interest Income", total_interest))
    steps.append(("Dividends & MF Income", ais_data['dividends'] + ais_data['mutual_fund_income']))
    steps.append(("Other Custom Income (.env)", custom_other_income))
    steps.append(("STCG (Equity)", stcg))
    steps.append(("LTCG (Equity)", ltcg))
    steps.append(("Gross Total Income (GTI)", gross_total_income))
    
    taxable_slab_income = slab_gross_income
    slab_tax = 0
    
    if regime == 'NEW':
        # FY 2026-27 New Regime Standard Deduction
        std_deduction = min(75000, gross_salary_honorarium)
        taxable_slab_income = max(0, taxable_slab_income - std_deduction)
        
        steps.append(("Standard Deduction", -std_deduction))
        steps.append(("Net Taxable Slab Income", taxable_slab_income))
        
        # FY 2026-27 New Regime Slabs
        slabs = [
            (400000, 0.00), (400000, 0.05), (400000, 0.10),
            (400000, 0.15), (400000, 0.20), (400000, 0.25)
        ]
        
        remaining = taxable_slab_income
        for limit, rate in slabs:
            if remaining > 0:
                taxable_amount = min(remaining, limit)
                slab_tax += taxable_amount * rate
                remaining -= taxable_amount
            else:
                break
                
        if remaining > 0:
            slab_tax += remaining * 0.30 
            
        rebate_threshold = 1200000

    elif regime == 'OLD':
        # FY 2026-27 Old Regime Standard Deduction
        std_deduction = min(50000, gross_salary_honorarium)
        steps.append(("Standard Deduction", -std_deduction))
        
        # Deductions Implementation (Applied against slab income, not capital gains)
        allowed_80c = min(150000, deduction_80c)
        allowed_80tta = min(10000, ais_data['savings_bank_interest']) 
        total_deductions = allowed_80c + deduction_80d + allowed_80tta
        
        steps.append(("Chapter VI-A Deductions", -total_deductions))
        
        taxable_slab_income = max(0, slab_gross_income - std_deduction - total_deductions)
        steps.append(("Net Taxable Slab Income", taxable_slab_income))
        
        # FY 2026-27 Old Regime Slabs (< 60 years)
        slabs = [(250000, 0.00), (250000, 0.05), (500000, 0.20)]
        
        remaining = taxable_slab_income
        for limit, rate in slabs:
            if remaining > 0:
                taxable_amount = min(remaining, limit)
                slab_tax += taxable_amount * rate
                remaining -= taxable_amount
            else:
                break
        
        if remaining > 0:
            slab_tax += remaining * 0.30
            
        rebate_threshold = 500000

    else:
        raise ValueError("Invalid Regime. Set TAX_REGIME to NEW or OLD in .env")

    # 3. Tax on Capital Gains
    stcg_tax = stcg * 0.20  # Flat 20% on STCG
    ltcg_tax = max(0, ltcg - 125000) * 0.125  # 12.5% on LTCG exceeding 1.25L
    
    total_tax_before_rebate = slab_tax + stcg_tax + ltcg_tax
    net_taxable_total_income = taxable_slab_income + stcg + ltcg
    
    steps.append(("Tax on Normal Slab Income", slab_tax))
    steps.append(("Tax on STCG @ 20%", stcg_tax))
    steps.append(("Tax on LTCG @ 12.5% (above 1.25L)", ltcg_tax))
    steps.append(("Total Gross Tax", total_tax_before_rebate))
    
    # 4. Rebate u/s 87A
    # Note: 87A rebate does NOT apply to LTCG u/s 112A. 
    # It applies to Normal Tax + STCG Tax if Total Taxable Income <= Threshold.
    rebate = 0
    if net_taxable_total_income <= rebate_threshold:
        max_rebate_allowed = slab_tax + stcg_tax
        if regime == 'NEW':
            rebate = min(max_rebate_allowed, 60000)
        else:
            rebate = min(max_rebate_allowed, 12500)
            
    steps.append(("Rebate u/s 87A", -rebate))

    # 5. Cess Calculation
    tax_after_rebate = max(0, total_tax_before_rebate - rebate)
    cess = tax_after_rebate * 0.04
    total_tax_liability = tax_after_rebate + cess
    
    steps.append(("Health & Education Cess (4%)", cess))
    steps.append(("Total Tax Liability", total_tax_liability))
    
    # DataFrame formatting
    df = pd.DataFrame(steps, columns=['Particulars', 'Amount (INR)'])
    df['Amount (INR)'] = df['Amount (INR)'].apply(lambda x: f"₹ {x:,.2f}")
    
    return df, regime

def export_to_pdf(df, regime, filename="Advance_Tax_Computation.pdf"):
    """Renders the Pandas DataFrame into a PDF document."""
    pdf = FPDF()
    pdf.add_page()
    
    # Title
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(190, 10, f"Step-wise Tax Computation - FY 2026-27 ({regime} Regime)", ln=True, align='C')
    pdf.ln(5)
    
    # Table Headers
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(130, 10, "Particulars", border=1, align='C')
    pdf.cell(60, 10, "Amount (INR)", border=1, ln=True, align='C')
    
    # Table Data
    for _, row in df.iterrows():
        # Highlight specific rows
        if "Liability" in row['Particulars'] or "Gross Total Income" in row['Particulars'] or "Total Gross Tax" in row['Particulars']:
            pdf.set_font("Arial", 'B', 11)
        else:
            pdf.set_font("Arial", '', 11)
            
        pdf.cell(130, 10, str(row['Particulars']), border=1)
        pdf.cell(60, 10, str(row['Amount (INR)']), border=1, ln=True, align='R')
        
    pdf.output(filename)
    print(f"\n[SUCCESS] Computation saved to: {filename}")

if __name__ == "__main__":
    computation_df, active_regime = compute_tax()
    
    # Terminal Output
    print(f"\n--- Advance Tax Computation ({active_regime} Regime) ---")
    print(computation_df.to_markdown(index=False))
    
    # PDF Output
