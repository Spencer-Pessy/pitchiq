"""Regression checks for safe rendering of third-party football feed text."""
from pathlib import Path
import unittest


class DynamicInputAccessibilityTests(unittest.TestCase):
    def test_adjustment_inputs_have_associated_names(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('<label for="${k}-${x}">${l}</label>', source)
        self.assertIn('aria-label="Home decimal odds"', source)
        self.assertIn('aria-label="Draw decimal odds"', source)
        self.assertIn('aria-label="Away decimal odds"', source)

    def test_keyboard_focus_and_reduced_motion_are_supported(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('textarea:focus-visible', source)
        self.assertIn('prefers-reduced-motion:reduce', source)
        self.assertIn('#splash{display:none!important}', source)


class BrowserForecastInputTests(unittest.TestCase):
    def test_missing_absence_counts_default_to_zero_in_browser_model(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("(1-.04*(Number(H.out)||0))", source)
        self.assertIn("(1-.04*(Number(A.out)||0))", source)


class FinishedMatchForecastIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_fixture_cards_explain_home_draw_away_probability_percentages(self):
        self.assertIn("Home = '+Math.round(r.ph*100)+'% · D (Draw) = '+Math.round(r.pd*100)+'% · A (Away) = '+Math.round(r.pa*100)+'%'", self.html)
        self.assertIn(".outcome-labels{display:block;white-space:normal", self.html)

    def test_finished_fixture_cards_use_only_archived_pre_match_forecasts(self):
        self.assertIn("const saved=tab==='done'?P[String(m.id)]:null;", self.html)
        self.assertIn("tab==='done'?(saved&&saved.p?savedForecast(saved.p):null):model(m.s)", self.html)
        self.assertIn("No archived pre-match forecast", self.html)

    def test_finished_match_detail_never_reconstructs_a_forecast(self):
        self.assertIn("f.status==='FINISHED'?P[String(f.id)]:null", self.html)
        self.assertIn("No forecast was archived before kickoff for this fixture", self.html)
        self.assertIn("const r=archived?savedForecast(archived.p):model(s)", self.html)
        self.assertIn("if(f.status==='FINISHED'){const editor=$('#res').nextElementSibling;if(editor)editor.remove();res();return}", self.html)

    def test_saved_scoreline_grid_uses_archived_expected_goal_rates(self):
        self.assertIn("function savedForecast(p)", self.html)
        self.assertIn("const lh=Number(p&&p.lh),la=Number(p&&p.la)", self.html)
        self.assertIn("top:all.slice(0,5).map(([h,a,value])=>[h,a,value/total])", self.html)


class MatchCentreGoalOutlookTests(unittest.TestCase):
    def test_goal_outlook_uses_existing_model_probabilities(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('probabilityRow("Over 2.5 goals",r.o25,"var(--ok)")', source)
        self.assertIn('probabilityRow("Both teams to score",r.bt,"var(--home)")', source)
        self.assertIn('probabilityRow("Under 2.5 goals",1-r.o25', source)
        self.assertIn(" probability", source)

    def test_goal_outlook_rejects_invalid_probabilities(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Number.isFinite(n)&&n>=0&&n<=1", source)
        self.assertIn("valid?percent+'%':'Unavailable'", source)


class MatchCentreTeamComparisonTests(unittest.TestCase):
    def test_match_centre_compares_verified_model_input_metrics(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('metricCompare("Goals scored per match",s.h.gf,s.a.gf)', source)
        self.assertIn('metricCompare("Goals conceded per match",s.h.ga,s.a.ga)', source)
        self.assertIn('metricCompare("Team rating",s.h.elo,s.a.elo)', source)
        self.assertIn('role="progressbar"', source)
        self.assertIn("Bars compare the supplied figures only; they are not a ranking", source)

    def test_comparison_bars_handle_missing_values_without_inventing_zero_data(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("validH=Number.isFinite(h),validA=Number.isFinite(a)", source)
        self.assertIn("(valid?value.toFixed(2):'—')", source)


class InternationalMatchCentreTests(unittest.TestCase):
    def test_international_tab_shows_filtered_live_upcoming_and_completed_counts(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('aria-label="International fixture summary"', source)
        self.assertIn("INTERNATIONAL MATCH CENTRE", source)
        self.assertIn("live.length+'</b><span>Live now", source)
        self.assertIn("upcoming.length+'</b><span>Upcoming", source)
        self.assertIn("completed.length+'</b><span>Completed", source)
        self.assertIn("counts reflect the filters selected below", source.lower())
        self.assertIn("const inactiveStatuses=new Set(['PST','CANC','SUSP','ABD'])", source)
        self.assertIn("!inactiveStatuses.has(f.status)&&Array.isArray(f.score)", source)
        self.assertIn("!inactiveStatuses.has(f.status)&&new Date(f.utc).getTime()>now", source)
        self.assertIn("tabsHtml()+filterHtml+summaryHtml+coverageHtml", source)
    def test_international_fixture_sections_use_responsive_two_column_grid(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("items.length?'<div class=\"fixture-grid\">'+items.map(card).join('')+'</div>'", source)
        self.assertIn(".fixture-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))", source)
        self.assertIn(".fixture-grid{grid-template-columns:1fr", source)


class WebsiteOutputSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_html_escape_helper_covers_html_metacharacters(self):
        self.assertIn("const esc=v=>String(v??'').replace(/[&<>", self.html)
        for replacement in ("&amp;", "&lt;", "&gt;", "&#39;"):
            with self.subTest(replacement=replacement):
                self.assertIn(replacement, self.html)

    def test_player_comparison_sort_is_null_safe_and_scope_is_clear(self):
        self.assertIn("playerSort='goals'", self.html)
        self.assertIn("playerSort==='assists'?'a':playerSort==='contributions'?'gapm':'g'", self.html)
        self.assertIn("if(av==null)return 1;if(bv==null)return -1", self.html)
        self.assertIn('complete league-wide assists ranking', self.html)
        self.assertIn("ps.onchange=e=>{playerSort=e.target.value;list()}", self.html)

    def test_competition_breakdown_includes_home_and_away_expected_goals_error(self):
        self.assertIn("homeError=0,awayError=0,homeBias=0,awayBias=0,goalN=0", self.html)
        self.assertIn("homeMae:goalN?homeError/goalN:null", self.html)
        self.assertIn("awayMae:goalN?awayError/goalN:null", self.html)
        self.assertIn("homeBias:goalN?homeBias/goalN:null", self.html)
        self.assertIn("awayBias:goalN?awayBias/goalN:null", self.html)
        self.assertIn("xG bias H/A", self.html)
        self.assertIn("xG MAE H/A", self.html)
        self.assertIn("not a league ranking or proof of model strength", self.html)

    def test_retired_api_football_injury_panel_is_not_rendered(self):
        self.assertNotIn("From API-Football", self.html)
        self.assertNotIn("if(f.inj)", self.html)

    def test_provider_text_is_escaped_before_html_interpolation(self):
        fields = (
            "r.p.comp", "r.p.h", "r.p.a", "x.name", "x.m.comp", "x.m.h", "x.m.a",
            "T[k].name", "r.team", "p.name", "p.team", "m.comp", "m.h", "m.a",
            "s[k][x]", "f.comp", "f.h", "f.a", "e.player", "e.info", "side", "e.minute",
            "p.n",
        )
        for field in fields:
            with self.subTest(field=field):
                self.assertIn("esc(" + field, self.html)
                self.assertNotIn("${" + field + "}", self.html)




class NewsAndSocialContactTests(unittest.TestCase):
    def test_news_tab_exposes_all_confirmed_pitchiq_social_contacts(self):
        source = Path("index.html").read_text(encoding="utf-8")
        for value in (
            "FOLLOW PITCH IQ", "Join the conversation",
            "https://www.tiktok.com/@pitch.iq04",
            "https://www.instagram.com/pitch.iq04/",
            "https://x.com/PitchIQ04",
            "https://t.me/pitchiq_picks",
            "https://t.me/PitchIQPicks_bot",
            "Facebook", "Ray Spencer", "profile link to be confirmed",
        ):
            with self.subTest(value=value):
                self.assertIn(value, source)

    def test_social_contact_links_open_safely_in_new_tabs(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('class="social-grid" aria-label="PitchIQ social media contacts"', source)
        self.assertIn('target="_blank" rel="noopener noreferrer"><b>TikTok</b>', source)
        self.assertIn('target="_blank" rel="noopener noreferrer"><b>Instagram</b>', source)
        self.assertIn('target="_blank" rel="noopener noreferrer"><b>X</b>', source)


class ReferralAttributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_referral_source_is_validated_and_attributed_in_goatcounter(self):
        self.assertIn("function pitchReferralSource(){", self.html)
        self.assertIn("new URLSearchParams(location.search)", self.html)
        self.assertIn("params.get('ref')||params.get('utm_source')", self.html)
        self.assertIn("params.get('source')||params.get('src')", self.html)
        self.assertIn("/^[a-z0-9_-]{1,40}$/i.test(source)", self.html)
        self.assertIn("return source?'PitchIQ referral: '+source:referrer", self.html)

    def test_campaign_parameters_are_removed_from_analytics_page_path(self):
        self.assertIn("['ref','utm_source','utm_campaign','campaign','source','src'].forEach", self.html)
        self.assertIn("url.searchParams.delete(key)", self.html)
        self.assertIn("return url.pathname+url.search", self.html)
        self.assertIn("window.goatcounter={", self.html)


class NestedFixtureSearchTests(unittest.TestCase):
    def test_team_search_filters_nested_fixture_grid_cards_and_day_headings(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("document.querySelectorAll('button.card[data-id], .results-card').forEach(card=>", source)
        self.assertIn(".results-card", source)
        self.assertIn("document.querySelectorAll('.day').forEach(day=>", source)
        self.assertIn("let sibling=day.nextElementSibling,any=false", source)
        self.assertIn("sibling.matches('button.card[data-id]')", source)
        self.assertNotIn("[...$('#app').children].forEach(el=>", source)


class FloatingMatchBackButtonTests(unittest.TestCase):
    def test_back_control_stays_visible_on_club_and_international_match_details(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn(".back.back-floating{position:fixed", source)
        self.assertIn("bottom:calc(env(safe-area-inset-bottom,0px) + 18px)", source)
        self.assertIn("z-index:60", source)
        self.assertIn("function floatBackButton(){window.scrollTo(0,0);document.documentElement.scrollTop=0;document.body.scrollTop=0;const app=$('#app');if(app)app.scrollTop=0;const button=$('#bk');if(button)button.classList.add('back-floating')}", source)
        self.assertIn("window.scrollTo(0,0)", source)
        self.assertIn("document.documentElement.scrollTop=0", source)
        self.assertIn("document.body.scrollTop=0", source)
        self.assertIn("if(app)app.scrollTop=0", source)
        self.assertGreaterEqual(source.count("floatBackButton();"), 3)

    def test_floating_back_control_keeps_a_clear_accessible_label(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('<button class="back" id="bk">← All matches</button>', source)
        self.assertIn('<button class="back" id="bk">← International</button>', source)
        self.assertIn('<button class="back" id="bk">← Back to International</button>', source)


class MobileTouchTargetTests(unittest.TestCase):
    def test_mobile_interactive_controls_have_minimum_44px_touch_targets(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("@media(max-width:600px){button,input,select,textarea{min-height:44px}}", source)


class PublishedResultsPresentationTests(unittest.TestCase):
    def test_results_view_has_published_pick_summary_and_empty_state(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("PITCH IQ PUBLISHED PICK TRACKER", source)
        self.assertIn("Results that match our picks.", source)
        self.assertIn("Settled picks", source)
        self.assertIn("Awaiting full time", source)
        self.assertIn("No published picks to score yet", source)
        self.assertIn("No forecasts are invented to fill the record", source)

    def test_results_accuracy_uses_only_valid_settled_published_picks(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("typeof r.correct==='boolean'", source)
        self.assertIn("const hits=sorted.filter(r=>r.correct===true).length,misses=sorted.length-hits", source)
        self.assertIn("Accuracy uses settled published picks only; pending picks are excluded", source)
        self.assertIn("saved pre-match pick and probability are never replaced", source)


class PicksPresentationTests(unittest.TestCase):
    def test_picks_screen_explains_shortlist_and_market_freshness(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("PITCH IQ MODEL WATCHLIST", source)
        self.assertIn("Next 36 hours", source)
        self.assertIn("eligible matches", source)
        self.assertIn("Market snapshot fresh", source)
        self.assertIn("Market snapshot paused", source)
        self.assertIn("Confidence is not certainty", source)

    def test_pick_cards_show_probability_without_changing_model_selection(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('class="card pick-card"', source)
        self.assertIn('class="pick-meter" aria-label="Leading outcome probability"', source)
        self.assertIn("Math.max(0,Math.min(100,Math.round(x.c*100)))", source)
        self.assertIn("sort((a,b)=>pk=='gap'", source)
        self.assertIn("No eligible fixtures right now", source)


class MatchPreviewTests(unittest.TestCase):
    def test_match_detail_has_dynamic_preview_and_discloses_missing_context(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const outcomeNames=[f.h+' win','Draw',f.a+' win']", source)
        self.assertIn("<h2>Why PitchIQ favours this outcome</h2>", source)
        self.assertIn("Form comparison", source)
        self.assertIn("Team strength", source)
        self.assertIn("Expected goal balance", source)
        self.assertIn("confirmed lineups, tactics, weather or late team news", source)
        self.assertIn("${preview}<div class=\"panel\"><h2>Forecast breakdown</h2>", source)


class HomepageOverviewTests(unittest.TestCase):
    def test_upcoming_tab_has_live_dataset_overview_panel(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function overviewHtml()", source)
        self.assertIn("FREE FOOTBALL INTELLIGENCE", source)
        self.assertIn("Upcoming fixtures", source)
        self.assertIn("Live matches", source)
        self.assertIn("Competitions covered", source)
        self.assertIn("Scores and match status depend on source availability", source)
        self.assertNotIn("Data refreshed", source)
        self.assertNotIn("refreshedAt", source)
        self.assertIn("(tab==='up'?overviewHtml():'')", source)
        self.assertIn("$('#app').innerHTML=head()+tabsHtml()+(tab=='up'?overviewHtml():'')+", source)
        self.assertIn("if(tab=='up'&&ms.length)html+='<div class=\"fixture-grid\">';", source)
        self.assertIn(".fixture-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))", source)
        self.assertIn(".fixture-grid{grid-template-columns:1fr", source)



class HeadToHeadPresentationTests(unittest.TestCase):
    def test_club_details_render_h2h_and_international_details_show_research_only_ratings(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function h2hPanel(home,away,summary)", source)
        self.assertIn("${h2hPanel(f.h,f.a,f.h2h)}", source)
        self.assertNotIn("function internationalH2H(f)", source)
        self.assertNotIn("h2hPanel(f.h,f.a,internationalH2H(f))", source)
        self.assertIn("INTERNATIONAL TEAM STRENGTH · RESEARCH DATA", source)
        self.assertIn("They are not calibrated match probabilities", source)
        self.assertIn("International forecasts are not enabled", source)

    def test_international_details_do_not_use_h2h_or_publish_forecasts(self):
        source = Path("index.html").read_text(encoding="utf-8")
        start = source.index("function internationalDetail()")
        end = source.find("\nfunction ", start + 10)
        detail = source[start:end if end >= 0 else len(source)]
        self.assertNotIn("h2hPanel", detail)
        self.assertNotIn("internationalH2H", detail)
        self.assertIn("INTERNATIONAL TEAM STRENGTH · RESEARCH DATA", detail)
        self.assertIn("International forecasts are not enabled", detail)
        self.assertIn("No 1X2 probabilities or expected-goals estimates are published", detail)


class OddsFreshnessWebTests(unittest.TestCase):
    def test_market_value_comparison_requires_fresh_snapshot(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("oddsFresh=marketSnapshotFresh(D.odds_updated)", source)
        self.assertEqual(source.count("oddsFresh=marketSnapshotFresh(D.odds_updated)"), 2)
        self.assertIn("if(oddsFresh&&Array.isArray(m.odds)", source)
        self.assertIn("Market snapshot is stale", source)

    def test_invalid_market_prices_are_not_used_for_value_comparison(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Number.isFinite(Number(x))&&Number(x)>1&&Number(x)<1000", source)

    def test_historical_bookmaker_benchmark_requires_pre_forecast_timestamped_odds(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function historicalMarketSnapshotValid(forecast)", source)
        self.assertIn("oddsAt<=made&&made<=kickoff", source)
        self.assertIn("historicalMarketSnapshotValid(r.p)", source)
        self.assertIn("oddsTimingExcluded++", source)
        self.assertIn("Excluded undated or post-forecast odds snapshots", source)
        self.assertIn("Only snapshots with a known capture timestamp no later than the original forecast are included", source)

class PublishedPicksResultsWebTests(unittest.TestCase):
    def test_completed_match_detail_loads_verified_events_and_statistics(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("fetch('details.json?'+Date.now())", source)
        self.assertIn("MATCH_DETAILS=matchDetails||{matches:{}}", source)
        self.assertIn("function matchEventsMarkup(f)", source)
        self.assertIn("function matchStatsMarkup(f)", source)
        self.assertIn("events_available!==true", source)
        self.assertIn("stats_available!==true", source)
        self.assertIn("Source: SportAPI", source)
        self.assertIn("${isDone?matchEventsMarkup(f)+matchStatsMarkup(f):''}", source)

    def test_older_published_results_open_a_standalone_match_detail(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("if(!sel&&tab==='done')", source)
        self.assertIn("publishedResultDetail(published)", source)
        self.assertIn("function publishedResultDetail(r)", source)
        self.assertIn("These are the original probabilities saved with the published selection", source)


    def test_settled_results_cards_are_buttons_linked_to_fixture_ids(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('type="button" class="card results-card', source)
        self.assertIn('data-id="\'+esc(r.id)+\'"', source)
        self.assertIn('aria-label="Open match details:', source)
        self.assertIn("document.querySelectorAll('button.card').forEach", source)

    def test_results_tab_shows_only_published_picks_and_keeps_pending_separate(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("fetch('daily/published_picks.json?'", source)
        self.assertIn("function publishedResultsHtml()", source)
        self.assertIn("Q?.pending", source)
        self.assertIn("Q?.results", source)
        self.assertIn("Awaiting full time", source)
        self.assertIn("Settled published picks", source)
        self.assertIn("Pending picks are not counted in the accuracy rate", source)
        self.assertIn("original fixture ID", source)

    def test_social_preview_metadata_and_small_screen_layout_exist(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('property="og:title"', source)
        self.assertIn('property="og:description"', source)
        self.assertIn('property="og:image"', source)
        self.assertIn('name="twitter:card"', source)
        self.assertIn("@media(max-width:480px)", source)
        self.assertIn(".cols,.stats{grid-template-columns:1fr}", source)


class InternationalStatusPresentationTests(unittest.TestCase):
    def test_international_view_groups_live_and_non_playable_statuses_safely(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const liveStatuses=new Set(['1H','HT','2H','ET','P','LIVE'])", source)
        self.assertIn("const inactiveStatuses=new Set(['PST','CANC','SUSP','ABD'])", source)
        self.assertIn("!inactiveStatuses.has(f.status)&&Array.isArray(f.score)", source)
        self.assertIn("!inactiveStatuses.has(f.status)&&new Date(f.utc).getTime()>now", source)
        self.assertIn("ABD:'ABANDONED',LIVE:'LIVE'", source)



class MatchCentreOutcomeDonutTests(unittest.TestCase):
    def test_1x2_donut_uses_the_existing_normalized_model_probabilities(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const outcomeTotal=probs.reduce", source)
        self.assertIn("Math.abs(outcomeTotal-1)<=0.01", source)
        self.assertIn("conic-gradient(var(--home)", source)
        self.assertIn('role="img" aria-label="${esc(f.h)} win ${pct(r.ph)}', source)
        self.assertIn("${probabilityDonut}", source)
        self.assertIn("MODEL OUTCOME SPLIT", source)

    def test_invalid_outcome_probabilities_do_not_render_a_donut(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("value!==null&&value!==undefined", source)
        self.assertIn("Outcome probability chart unavailable", source)


if __name__ == "__main__":
    unittest.main()


class InputSignalDiagnosticsWebTests(unittest.TestCase):
    def test_record_view_discloses_saved_input_diagnostics_and_small_samples(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Input-signal diagnostics", source)
        self.assertIn("const snapRows=rows.filter(r=>r.p.inputs?.schema===2)", source)
        self.assertIn("Forward-only controlled model ablation", source)
        self.assertIn("without_elo_or_form", source)
        self.assertIn("original saved calibration", source)
        self.assertIn("const diagSummary=(name,items)=>", source)
        self.assertIn("New forecasts will populate these checks after their matches finish", source)
        self.assertIn("Only forecasts with complete saved inputs and calibration are included", source)
        self.assertIn("Groups below 10 matches are monitoring-only", source)
        self.assertIn("Venue sample (weaker side)", source)
        self.assertIn("Recent form edge", source)
        self.assertIn("s.length>=1&&s.length<=5", source)


class CalibrationDisplayTests(unittest.TestCase):
    def test_record_view_shows_weighted_calibration_error_and_caution(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const ece=n?confBins.reduce", source)
        self.assertIn("Expected calibration error (lower is better)", source)
        self.assertIn("Largest populated-band gap", source)
        self.assertIn("not a reason to recalibrate on their own", source)


class BinaryMarketCalibrationWebTests(unittest.TestCase):
    def test_record_view_scores_goal_market_probabilities(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const binaryMetric=key=>", source)
        self.assertIn("Over 2.5 · Brier / ECE", source)
        self.assertIn("BTTS · Brier / ECE", source)


class OutcomeClassCalibrationWebTests(unittest.TestCase):
    def test_record_view_compares_home_draw_away_probabilities_separately(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const outcomeClassRows=", source)
        self.assertIn("Home / draw / away calibration", source)
        self.assertIn("Mean probability", source)
        self.assertIn("Observed rate", source)
        self.assertIn("one outcome as a yes/no event", source)


class BaselineComparisonWebTests(unittest.TestCase):
    def test_record_view_discloses_rolling_prior_and_fair_bookmaker_comparison(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Baseline comparison", source)
        self.assertIn("Competition-aware rolling prior", source)
        self.assertIn("const rollingPrior=scoreSummary(priorRows),competitionRollingPrior=scoreSummary(competitionPriorRows)", source)
        self.assertIn("five prior-match equivalents", source)
        self.assertIn("updates only after earlier kickoffs", source)
        self.assertIn("matches at the same kickoff share the same prior", source)
        self.assertIn("overround removed", source)
        self.assertIn("PitchIQ and bookmaker rows use the exact same odds-available matches", source)
        self.assertIn("PitchIQ minus bookmaker · Brier", source)
        self.assertIn("Bookmaker comparison by competition", source)
        self.assertIn("small samples (especially below 20)", source)

class AccuracyConfidenceIntervalWebTests(unittest.TestCase):
    def test_record_view_shows_wilson_interval_for_accuracy(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const wilson=(successes,total)=>", source)
        self.assertIn("95% Wilson interval:", source)

class AblationUncertaintyWebTests(unittest.TestCase):
    def test_record_view_displays_paired_bootstrap_interval(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Paired 95% CI", source)
        self.assertIn("brier_delta_ci_95", source)
        self.assertIn("intervals crossing zero do not show a clear direction", source)


class ExactScorelineDiagnosticsWebTests(unittest.TestCase):
    def test_record_view_replays_normalised_dixon_coles_score_grid(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const scorelineRows=[];let scorelineExcluded=0", source)
        self.assertIn("for(let i=0;i<8;i++)for(let j=0;j<8;j++)", source)
        self.assertIn("pois(lh,i)*pois(la,j)*tau(i,j)", source)
        self.assertIn("actualProbability/total", source)
        self.assertIn("Exact-scoreline evaluation", source)
        self.assertIn("Exact-score negative log likelihood", source)
        self.assertIn("Most-likely exact score hit rate", source)
        self.assertIn("outside the grid are excluded", source)
        self.assertIn("rounded to four decimals", source)
        self.assertIn("lower negative log likelihood is better", source)



class ExactScorelineCalibrationWebTests(unittest.TestCase):
    def test_record_view_checks_top_score_confidence_and_top_three_coverage(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("top1Probability:top1.p/total", source)
        self.assertIn("top3Probability:top3Mass/total", source)
        self.assertIn("top1Hit,top3Probability:top3Mass/total,top3Hit", source)
        self.assertIn("Top-score confidence calibration", source)
        self.assertIn("Top-score probability", source)
        self.assertIn("Actual hit rate", source)
        self.assertIn("Top-three probability mass / actual coverage", source)
        self.assertIn("Sparse bins are descriptive only", source)

class ExpectedGoalsCalibrationWebTests(unittest.TestCase):
    def test_record_view_displays_home_and_away_expected_goals_bands(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Expected-goals calibration", source)
        self.assertIn('xgCalibration("lh",0)', source)
        self.assertIn('xgCalibration("la",1)', source)
        self.assertIn("Mean predicted", source)
        self.assertIn("Mean actual", source)
        self.assertIn("monitoring-only", source)
        self.assertIn("no automatic model correction is applied", source)


class ScorelineBaselineComparisonWebTests(unittest.TestCase):
    def test_record_view_displays_paired_dixon_coles_baseline(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("Dixon–Coles vs independent Poisson", source)
        self.assertIn("mean_delta_dc_minus_independent", source)
        self.assertIn("delta_ci_95", source)
        self.assertIn("Negative NLL difference favours Dixon–Coles", source)
        self.assertIn("D?.scoreline_baseline", source)


class ForwardResearchPendingStateTests(unittest.TestCase):
    def test_record_view_explains_when_forward_research_has_no_scored_sample(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("No completed research sample has been scored yet.", source)
        self.assertIn("These forward-only forecasts are waiting for full-time results", source)
        self.assertIn("Research scores update as saved forecasts reach full time.", source)


class InternationalGenderPresentationTests(unittest.TestCase):
    def test_international_cards_label_mens_and_womens_streams(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("f.gender==='women'?'Women':f.gender==='men'?'Men':''", source)
        self.assertIn("const meta=[gender,f.comp,f.country,kickoff]", source)


class InternationalFixtureGroupingTests(unittest.TestCase):
    def test_international_cards_show_local_kickoff_and_source(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("date.toLocaleString([],{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})", source)
        self.assertIn("f.source||'public fixture feed'", source)
        self.assertIn("Kickoff times use your device local time.", source)

    def test_international_view_separates_upcoming_live_and_completed_matches(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("section('Live now',liveSorted", source)
        self.assertIn("section('Upcoming fixtures',upcomingSorted", source)
        self.assertIn("section('Completed results',completedSorted.slice(0,12)", source)
        self.assertIn("No upcoming international fixtures are listed in the current snapshot.", source)
        self.assertIn("Showing the 12 most recent completed matches.", source)
        self.assertIn("I.scope||'Coverage may vary by competition and source.'", source)


class FeedHealthLabelTests(unittest.TestCase):
    def test_world_cup_euro_archive_is_not_mislabeled_as_all_international_fixtures(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("World Cup/EURO archive", source)
        self.assertNotIn("fixtures · international '", source)


class ServiceWorkerLiveDataTests(unittest.TestCase):
    def test_published_pick_ledger_uses_network_first_live_data_cache(self):
        source = Path("sw.js").read_text(encoding="utf-8")
        self.assertIn("pitchiq-cache-v12", source)
        self.assertIn("details.json", source)
        self.assertIn("url.pathname.endsWith('/daily/published_picks.json')", source)
        self.assertIn("fetch(request)", source)
        self.assertIn("{version: 1, pending: [], results: [], sent_ids: []}", source)

    def test_service_worker_precaches_every_manifest_install_icon(self):
        import json
        manifest = json.loads(Path("manifest.json").read_text(encoding="utf-8"))
        source = Path("sw.js").read_text(encoding="utf-8")
        core_line = next(line for line in source.splitlines() if line.startswith("const CORE = "))
        for icon in manifest["icons"]:
            with self.subTest(icon=icon["src"]):
                self.assertIn("'./" + icon["src"] + "'", core_line)
                self.assertTrue(Path(icon["src"]).is_file())


class InternationalFixtureFilterTests(unittest.TestCase):
    def test_international_view_exposes_gender_competition_and_search_filters(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('id="intlGender"', source)
        self.assertIn('id="intlCompetition"', source)
        self.assertIn('id="intlSearch"', source)
        self.assertIn("Team category", source)
        self.assertIn("Search teams, competition or country", source)

    def test_international_filter_state_is_applied_to_fixture_list(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("intlGender='all',intlCompetition='all',intlQuery=''", source)
        self.assertIn("const allFixtures=(I.fixtures||[])", source)
        self.assertIn("intlGender==='all'||gender===intlGender", source)
        self.assertIn("intlCompetition==='all'||String(f.comp||'Unknown competition')===intlCompetition", source)
        self.assertIn("searchable.includes(query)", source)
        self.assertIn("Showing '+valid.length+' of '+allFixtures.length+' fixtures", source)

    def test_international_search_keeps_focus_and_cursor_while_typing(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const start=e.target.selectionStart,end=e.target.selectionEnd", source)
        self.assertIn("next.focus();next.setSelectionRange(start,end)", source)

    def test_international_tab_discloses_source_and_gender_coverage(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("SNAPSHOT COVERAGE", source)
        self.assertIn("genderCounts.men", source)
        self.assertIn("genderCounts.women", source)
        self.assertIn("feed.espn_leagues_checked", source)
        self.assertIn("successful response can contain zero fixtures", source)
        self.assertIn("ESPN scoreboard requests:", source)
        self.assertIn("leagues responded at least once", source)
        self.assertIn("not a guarantee of competition coverage", source)

    def test_international_feed_warns_when_snapshot_is_older_than_12_hours(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const stale=age===null||age>12", source)
        self.assertIn("International feed may be delayed", source)
        self.assertIn("International feed may be delayed", source)
        self.assertIn("Fixtures are shown from the latest available source snapshot", source)
        self.assertIn("ageMs>=0?Math.round(ageMs/36e5):null", source)
        self.assertNotIn("hours old", source)

    def test_international_tab_still_omits_league_table(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("if(tab=='intl')return international()", source)
        self.assertIn("tab==='intl'?'':(' · standings '", source)
        self.assertNotIn("section('League table'", source)

class NewsTabRegressionTests(unittest.TestCase):
    def test_news_tab_is_reachable_and_keeps_news_separate_from_forecasts(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("['news','News']", source)
        self.assertIn("if(tab=='news')return news();", source)
        self.assertIn("PITCH IQ NEWSROOM", source)
        self.assertIn("Football stories, with sources attached.", source)
        self.assertIn("https://t.me/pitchiq_picks", source)
        self.assertIn("https://t.me/PitchIQPicks_bot", source)
        self.assertIn("News is not a prediction", source)
        self.assertIn("does not manufacture transfer rumours", source)

    def test_feedback_footer_is_only_added_to_news_tab(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("list=function(){_l();if(tab==='news')addFooter()};", source)
        self.assertEqual(source.count("function addFooter()"), 1)
        self.assertEqual(source.count("addFooter()"), 2)

    def test_news_tab_external_links_open_safely(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn('href="https://t.me/pitchiq_picks" target="_blank" rel="noopener noreferrer"', source)
        self.assertIn('href="https://t.me/PitchIQPicks_bot" target="_blank" rel="noopener noreferrer"', source)

class ServiceWorkerDataFallbackTests(unittest.TestCase):
    def test_http_errors_fall_back_to_last_known_good_data_snapshot(self):
        source = Path("sw.js").read_text(encoding="utf-8")
        self.assertIn("const cached = await caches.match(key);", source)
        self.assertIn("return cached || response;", source)
        self.assertIn("if (response.ok)", source)
        self.assertIn("await cache.put(key, response.clone());", source)

    def test_offline_data_cache_ignores_cache_busting_query_parameters(self):
        source = Path("sw.js").read_text(encoding="utf-8")
        self.assertIn("const key = new Request(url.origin + url.pathname);", source)
        self.assertIn("fetch(request)", source)
        self.assertIn("The page reads the snapshot's own updated timestamp", source)

class InternationalFixtureDetailTests(unittest.TestCase):
    def test_international_fixture_cards_open_a_research_only_detail_view(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function internationalDetail()", source)
        self.assertIn("if(tab==='intl'){internationalDetail();return}detail()", source)
        self.assertIn("INTERNATIONAL MATCH DETAIL", source)
        self.assertIn("INTERNATIONAL TEAM STRENGTH · RESEARCH DATA", source)
        self.assertIn("International forecasts are not enabled", source)
        self.assertNotIn("Fixture information only. Pitch IQ does not publish predictions or analysis for international matches.", source)
        self.assertIn("$('#bk').onclick=()=>pitchBack(()=>{tab='intl';sel=null;list()})", source)

class MainFeedFreshnessEdgeCaseTests(unittest.TestCase):
    def test_missing_invalid_and_future_timestamps_are_not_shown_as_fresh(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function clubFeedFresh(){", source)
        self.assertIn("const fresh=clubFeedFresh()", source)
        self.assertIn("fresh?'Club feed current':'Club feed delayed'", source)
        self.assertIn("Club feed last updated", source)
        self.assertIn("age>=-5*60e3&&age<=90*60e3", source)

class InternationalFreshnessEdgeCaseTests(unittest.TestCase):
    def test_missing_invalid_and_future_timestamps_trigger_warning(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("const updatedAt=Date.parse(I.updated||''),ageMs=now-updatedAt", source)
        self.assertIn("Number.isFinite(updatedAt)&&ageMs>=0", source)
        self.assertIn("const stale=age===null||age>12", source)
        self.assertIn("International feed may be delayed", source)
        self.assertNotIn("last successful snapshot is", source)
        self.assertNotIn("missing, invalid or in the future", source)

class OddsDisplayDisclosureTests(unittest.TestCase):
    def test_match_detail_discloses_saved_odds_snapshot_time_and_non_live_status(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("saved market snapshot, editable", source)
        self.assertIn("Market snapshot captured", source)
        self.assertIn("Stored pre-match prices, not live odds.", source)
        self.assertIn("f.odds_updated||D.odds_updated", source)
        self.assertIn("Snapshot is stale; automatic value comparisons are paused.", source)
        self.assertIn("No verified bookmaker snapshot is available for this fixture.", source)

class OddsFreshnessSafetyTests(unittest.TestCase):
    def test_market_snapshot_freshness_rejects_missing_invalid_future_and_old_times(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function marketSnapshotFresh(value)", source)
        self.assertIn("age>=0&&age<=36*3600e3", source)
        self.assertIn("automatic value comparisons are paused", source)

    def test_saved_odds_are_not_used_for_value_comparisons_after_expiry(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("oddsUsable=!!(f.odds_manual||marketSnapshotFresh(oddsAt))", source)
        self.assertIn("if(oddsUsable&&odds&&odds.every(x=>x>1))", source)

    def test_share_images_and_top_three_ignore_stale_market_prices(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("if(oddsFresh&&m.odds&&m.odds.every(o=>o>1))", source)
        self.assertIn("f.odds_manual||marketSnapshotFresh(f.odds_updated||D.odds_updated)", source)

class AndroidPwaBackNavigationTests(unittest.TestCase):
    def test_internal_routes_are_written_to_browser_history(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function pitchRoute(){return {pitchiq:true,tab,matchId:sel?String(sel.id):null}}", source)
        self.assertIn("function pitchPush(){history.pushState(pitchRoute(),'')}", source)
        self.assertIn("window.addEventListener('popstate'", source)
        self.assertIn("history.replaceState({pitchiq:true,tab:'up',matchId:null},'')", source)

    def test_tab_and_match_navigation_create_history_entries(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("tab=b.dataset.t;sel=null;pitchPush();list()", source)
        self.assertIn("sel.odds=sel.odds||null;pitchPush();if(tab==='intl')", source)

    def test_match_back_buttons_use_history_before_fallback(self):
        source = Path("index.html").read_text(encoding="utf-8")
        self.assertIn("function pitchBack(fallback){if(history.state&&history.state.pitchiq&&history.length>1)history.back();else fallback()}", source)
        self.assertGreaterEqual(source.count("onclick=()=>pitchBack("), 3)




class MobileFixtureCardRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_club_fixture_cards_have_clear_status_team_and_kickoff_hierarchy(self):
        self.assertIn('class="card fixture-card"', self.html)
        self.assertIn('class="fixture-card-head"', self.html)
        self.assertIn('class="fixture-teams"', self.html)
        self.assertIn('class="fixture-kickoff"', self.html)
        self.assertIn("FULL TIME", self.html)
        self.assertIn("UPCOMING", self.html)

    def test_international_fixture_cards_share_the_responsive_team_layout(self):
        self.assertIn("""return '<button class="card fixture-card" data-id="'+esc(f.id)+'">""", self.html)
        self.assertIn("esc(label(f)).toUpperCase()", self.html)

    def test_fixture_refresh_keeps_existing_home_draw_away_probability_labels(self):
        self.assertIn("Home = '+Math.round(r.ph*100)+'% · D (Draw) = '+Math.round(r.pd*100)+'% · A (Away) = '+Math.round(r.pa*100)+'%'", self.html)

    def test_fixture_cards_support_small_screens_and_reduced_motion(self):
        self.assertIn("@media(max-width:700px){.fixture-card", self.html)
        self.assertIn(".fixture-team.away{text-align:right}", self.html)
        self.assertIn("@media(prefers-reduced-motion:reduce)", self.html)


    def test_fixture_cards_use_bold_high_contrast_brand_surfaces(self):
        self.assertIn(".card.fixture-card{background:linear-gradient(125deg,#17243b 0%,#111b2b 56%,#241316 100%)", self.html)
        self.assertIn("background:#b5121b;color:#fff", self.html)
        self.assertIn("background:#123d70;color:#fff", self.html)
        self.assertIn("background:#075b3b;color:#fff", self.html)
        self.assertIn('class="fixture-status is-final">FULL TIME', self.html)


class FixtureStatusClarityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_international_live_phases_share_live_status_treatment(self):
        self.assertIn("['LIVE','1H','HT','2H','ET','P','PEN'].includes(s)", self.html)
        self.assertIn("statusClass(f)", self.html)

    def test_completed_and_disrupted_fixtures_have_distinct_status_styles(self):
        self.assertIn("['FT','AET'].includes(s)", self.html)
        self.assertIn("['PST','CANC','SUSP','ABD'].includes(s)", self.html)
        self.assertIn(".fixture-status.is-alert{border-color:#e5a52f;background:#69400a;color:#fff}", self.html)

    def test_unknown_status_is_not_misrepresented_as_upcoming(self):
        self.assertIn("return'is-neutral'", self.html)
        self.assertIn(".fixture-status.is-neutral{border-color:#64748b;background:#263449;color:#e8eef8}", self.html)


class ExplicitMatchDecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_outcome_decision_selects_home_draw_or_away_from_existing_probabilities(self):
        self.assertIn("function outcomeDecision(r,h,a)", self.html)
        self.assertIn("const probs=[r.ph,r.pd,r.pa].map(Number)", self.html)
        self.assertIn("index===0?'HOME WIN':index===1?'DRAW':index===2?'AWAY WIN'", self.html)
        self.assertIn("Two or more outcomes are tied at the top", self.html)

    def test_upcoming_and_completed_cards_show_decision_before_probability_bar(self):
        self.assertIn("decisionMarkup(r,m.h,m.a,'card',tab==='done')", self.html)
        self.assertIn(".fixture-decision.decision-home", self.html)
        self.assertIn(".fixture-decision.decision-draw", self.html)
        self.assertIn(".fixture-decision.decision-away", self.html)

    def test_match_detail_shows_decision_before_explanation_and_probability_breakdown(self):
        source = self.html
        start = source.index("function res()")
        end = source.index("(function(){\n const _p=picks;", start)
        detail = source[start:end]
        decision = detail.index("${decisionMarkup(r,f.h,f.a,'panel',!!archived)}")
        explanation = detail.index("${preview}")
        breakdown = detail.index('<h2>Forecast breakdown</h2>')
        self.assertLess(decision, explanation)
        self.assertLess(explanation, breakdown)
        self.assertIn("Why PitchIQ favours this outcome", detail)
        self.assertIn("ORIGINAL PRE-MATCH DECISION", source)

    def test_picks_tab_uses_the_same_explicit_decision_label(self):
        self.assertIn("decisionMarkup(x.r,x.m.h,x.m.a,'card',false)", self.html)

class SportAPILiveDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_live_snapshot_is_loaded_without_blocking_the_main_feed(self):
        self.assertIn("fetch('live.json?'+Date.now())", self.html)
        self.assertIn("catch(()=>({matches:[]}))", self.html)
        self.assertIn("LIVE=liveFeed||{matches:[]};MATCH_DETAILS=matchDetails||{matches:{}};applyLiveFeed();list()", self.html)

    def test_live_scores_have_a_separate_visible_panel_and_are_escaped(self):
        self.assertIn("function livePanel(){", self.html)
        self.assertIn('class="live-score-panel"', self.html)
        self.assertIn("esc(item.comp)", self.html)
        self.assertIn("esc(item.h)", self.html)
        self.assertIn("esc(item.a)", self.html)

    def test_live_scores_refresh_automatically_without_reloading_the_page(self):
        self.assertIn("async function refreshLiveSnapshot(){", self.html)
        self.assertIn("fetch('live.json?'+Date.now())", self.html)
        self.assertIn("setInterval(refreshLiveSnapshot,60000)", self.html)
    def test_homepage_live_counter_includes_sportapi_fixtures_without_double_counting(self):
        self.assertIn("const feedMatches=liveFeedFresh()&&Array.isArray(LIVE.matches)?LIVE.matches:[];", self.html)
        self.assertIn("const liveCount=feedMatches.length+mainOnlyLive", self.html)
        self.assertIn("upcoming=future.filter(m=>!live(m)).length", self.html)

    def test_live_scores_are_hidden_when_snapshot_is_stale(self):
        self.assertIn("function liveFeedFresh(){", self.html)
        self.assertIn("age<=20*60e3", self.html)
        self.assertIn("liveFeedFresh()&&Array.isArray(LIVE.matches)", self.html)

    def test_stale_live_feed_shows_a_clear_member_facing_delay_notice(self):
        self.assertIn('class="panel live-score-delay"', self.html)
        self.assertIn("LIVE SCORES DELAYED", self.html)
        self.assertIn("Automatic recovery is active.", self.html)

    def test_live_snapshot_refresh_restores_original_match_state_before_reapplying(self):
        self.assertIn("const LIVE_BASE=new WeakMap();", self.html)
        self.assertIn("match.status=base.status;", self.html)
        self.assertIn("delete match.live_source;", self.html)
        self.assertIn("match.status=item.status==='HT'?'PAUSED':'IN_PLAY'", self.html)

    def test_sportapi_live_status_updates_existing_match_cards_and_detail(self):
        self.assertIn("match.status=item.status==='HT'?'PAUSED':'IN_PLAY'", self.html)
        self.assertIn("match.score=item.score", self.html)
        self.assertIn("const live=m=>(m.live_source==='SportAPI'?liveFeedFresh():clubFeedFresh())&&liveStatus(m);", self.html)
        self.assertIn("IN_PLAY:'LIVE',PAUSED:'HALF TIME'", self.html)
        self.assertIn("'IN_PLAY','PAUSED'", self.html)

class ClubFeedFreshnessDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = Path("index.html").read_text(encoding="utf-8")

    def test_primary_club_feed_has_a_ninety_minute_freshness_guard(self):
        self.assertIn("function clubFeedFresh(){", self.html)
        self.assertIn("age<=90*60e3", self.html)
        self.assertIn("const staleLive=m=>liveStatus(m)&&!live(m);", self.html)

    def test_stale_primary_live_rows_are_hidden_and_the_feed_delay_is_disclosed(self):
        self.assertIn("!staleLive(m)", self.html)
        self.assertIn("Club feed delayed", self.html)
        self.assertIn("Club feed last updated", self.html)
        self.assertIn("Live statuses from the stale club snapshot are hidden", self.html)

    def test_stale_match_centre_does_not_present_an_old_score_as_live(self):
        self.assertIn("isStaleLive?'STATUS UNCONFIRMED'", self.html)
        self.assertIn("isStaleLive?'SCORE DELAYED'", self.html)
        self.assertIn("Last live status is unconfirmed", self.html)
