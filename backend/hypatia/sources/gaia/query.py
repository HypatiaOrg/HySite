import time
import json
from datetime import datetime
import http.client as httplib
import urllib.parse as urllib
from xml.dom.minidom import parseString

import numpy as np
from astropy.time import Time
from astropy import units as u
from astropy.coordinates import SkyCoord, Distance

from hypatia.sources.gaia.db import (dr1_params, dr2_source_params, dr2_external_geometric_distance_params,
                                     dr2_params, dr3_params)


deg_per_mas = 1.0 / (1000.0 * 60.0 * 60.0)


class GaiaQuery:
    batch_size = 500
    cut_index = len('Gaia DR# ')
    dr1_params = set(dr1_params)
    dr2_params = set(dr2_params)
    dr3_params = set(dr3_params)
    host = "gea.esac.esa.int"
    port = 443
    pathinfo = "/tap-server/tap/async"

    def __init__(self, verbose=False):
        self.verbose = verbose
        self.gaia_dr1_data = None
        self.gaia_dr2_data = None
        self.gaia_dr3_data = None
        self.star_dict = None
        # the slow mode: the batch size a data release was brought down to in this run, see query_source
        self.slow_batch_sizes = {}

    def get_query_params(self, dr_num: int) -> set[str]:
        if dr_num == 1:
            requested_params = self.dr1_params
        elif dr_num == 2:
            requested_params = self.dr2_params
        elif dr_num == 3:
            requested_params = self.dr3_params
        else:
            raise ValueError(f"The given Gaia Data Release number {str(dr_num)} is not expected.")
        return requested_params

    def wait_for_job(self, jobid: str, query_str: str, dr_num: int = 2):
        # Check job status, wait until finished
        while True:
            connection = httplib.HTTPSConnection(self.host, self.port)
            connection.request("GET", self.pathinfo + "/" + jobid)
            response = connection.getresponse()
            data = response.read()

            # XML response: parse it to obtain the current status #(you may use pathinfo/jobid/phase entry point to avoid XML parsing)
            dom = parseString(data)
            phaseElement = dom.getElementsByTagName('uws:phase')[0]
            phaseValueElement = phaseElement.firstChild
            phase = phaseValueElement.toxml()
            if self.verbose:
                print(f'  Gaia DR{dr_num} Fetch: {phase} - Job ID: {jobid} Time: {str(datetime.now())}')

            # Check finished
            if phase == 'COMPLETED':
                break
            elif phase == 'ERROR':
                raise Exception(f'Gaia Error for Query String: {query_str}')
            elif phase == 'ABORTED':
                # The archive gave up on the job, and it will never be COMPLETED: before 2026-12-13 this loop
                # asked again for ever. It stops a job that runs past its time limit, 60 seconds for an
                # anonymous user.
                raise TimeoutError(f'The Gaia archive ({self.host}) stopped the Data Release {dr_num} job '
                                   f'{jobid} before it finished; it stops a job that runs longer than its '
                                   f'time limit (60 seconds). The archive may be slow today: try again later, '
                                   f'or set GAIA_ARCHIVE_OFF={dr_num} to run without new Data Release {dr_num} '
                                   f'records. The query began: {query_str.strip()[:200]}')

            # wait and repeat
            time.sleep(0.2)
            connection.close()
        # Get results
        connection = httplib.HTTPSConnection(self.host, self.port)
        connection.request("GET", self.pathinfo + "/" + jobid + "/results/result")
        response = connection.getresponse()
        data = response.read().decode('iso-8859-1')
        return json.loads(data)

    def request_job(self, query_text: str, dr_num: int = 2):
        # Create job
        params = urllib.urlencode({
            "REQUEST": "doQuery",
            "LANG": "ADQL",
            "FORMAT": "json",
            "PHASE": "RUN",
            "JOBNAME": "Any name (optional)",
            "JOBDESCRIPTION": "Any description (optional)",
            "QUERY": query_text,
        })
        headers = {"Content-type": "application/x-www-form-urlencoded", "Accept": "text/plain"}
        connection = httplib.HTTPSConnection(self.host, self.port)
        connection.request("POST", self.pathinfo, params, headers)
        # Status
        response = connection.getresponse()
        # Server job location (URL)
        location = response.getheader("location")
        # Jobid
        jobid = location[location.rfind('/') + 1:]
        if self.verbose:
            print("Gaia Batch Query - Job id: " + jobid)
        connection.close()
        return self.wait_for_job(jobid, query_text,  dr_num)

    def process_job(self, raw_results, queried_ids: list[int], dr_num: int = 2):
        metadata = raw_results['metadata']
        data_names = [param_dict['name'] for param_dict in metadata]
        requested_names = {param_name for param_name in data_names if param_name in self.get_query_params(dr_num=dr_num)}
        data = [{key: value for key, value in zip(data_names, data_row) if key in requested_names and value is not None}
                for data_row in raw_results['data']]
        sources_dict = {}
        for params_dict in data:
            found_params = set(params_dict.keys()) & requested_names
            if {'ra', 'dec', 'pmra', 'pmdec', 'ref_epoch'} - found_params == set():
                # if parallax is available, do a more precise calculation using the distance.
                if np.ma.is_masked(params_dict['parallax']) or params_dict['parallax'] < 0.0:
                    icrs = SkyCoord(ra=params_dict['ra'] * u.deg, dec=params_dict['dec'] * u.deg,
                                    pm_ra_cosdec=params_dict['pmra'] * u.mas / u.yr,
                                    pm_dec=params_dict['pmdec'] * u.mas / u.yr,
                                    obstime=Time(params_dict['ref_epoch'], format='decimalyear'))
                else:
                    icrs = SkyCoord(ra=params_dict['ra'] * u.deg, dec=params_dict['dec'] * u.deg,
                                    distance=Distance(parallax=params_dict['parallax'] * u.mas, allow_negative=False),
                                    pm_ra_cosdec=params_dict['pmra'] * u.mas / u.yr,
                                    pm_dec=params_dict['pmdec'] * u.mas / u.yr,
                                    obstime=Time(params_dict['ref_epoch'], format='decimalyear'))
                J2000 = icrs.apply_space_motion(Time(2000.0, format='decimalyear'))
                params_dict['raj2000'] = J2000.ra.degree
                params_dict['decj2000'] = J2000.dec.degree
                params_dict['raj2000_error'] = params_dict['ra_error'] * deg_per_mas
                params_dict['decj2000_error'] = params_dict['dec_error'] * deg_per_mas
            sources_dict[params_dict['source_id']] = params_dict
        # handle the null results when the query data ia not returned
        for query_id in queried_ids:
            if query_id not in sources_dict.keys():
                sources_dict[query_id] = {'source_id': query_id}
        return sources_dict

    def query_text(self, sub_list: list[str], dr_num: int) -> str:
        """The archive query for the stars of one batch. The stars are named in one IN list: until 2026-12-13
        they were a chain of ORs, which the archive answers far more slowly (that day it could not finish 50
        stars of Data Release 2 in its 60 seconds as ORs, and finished 500 as an IN list)."""
        if dr_num == 2:
            column_names = [f'g.{param}' for param in dr2_source_params] + [f'd.{param_e}' for param_e in dr2_external_geometric_distance_params]
            return f"""SELECT {', '.join(column_names)}
                       FROM gaiadr{dr_num}.gaia_source AS g
                       INNER JOIN external.gaiadr2_geometric_distance AS d
                       ON d.source_id = g.source_id
                       WHERE d.source_id IN ({', '.join(sub_list)});"""
        return f"""SELECT {', '.join(list(self.get_query_params(dr_num=dr_num)))}
                   FROM gaiadr{dr_num}.gaia_source
                   WHERE source_id IN ({', '.join(sub_list)});"""

    def query_source(self, simbad_formatted_name_list, dr_num=2):
        """Ask the archive about these stars, a batch at a time, and keep the answers in self.star_dict.

        The slow mode (the owner's design, 2026-12-13): when the archive stops a batch's job because it ran
        past the time limit, the same stars are asked for again in a batch half the size, and so on down to
        one star at a time: 500, 250, 125, 62, 31, 15, 7, 3, 1. The size that worked is kept for the rest of
        the run for that data release, so the archive is not made to fail again at every batch. One star
        that still cannot be answered stops the run with the archive's error."""
        pending = [gaia_name[self.cut_index:] for gaia_name in simbad_formatted_name_list]
        self.star_dict = {}
        while pending:
            batch_size = self.slow_batch_sizes.get(dr_num, self.batch_size)
            sub_list = pending[:batch_size]
            try:
                raw_results = self.request_job(self.query_text(sub_list, dr_num=dr_num), dr_num=dr_num)
            except TimeoutError:
                if len(sub_list) == 1:
                    raise
                self.slow_batch_sizes[dr_num] = len(sub_list) // 2
                # always said, verbose or not: from here on the run is much slower, and a person should know why
                print(f'  Gaia DR{dr_num} slow mode: the archive stopped a job for {len(sub_list)} stars at its '
                      f'time limit; asking again in batches of {self.slow_batch_sizes[dr_num]}.')
                continue
            pending = pending[len(sub_list):]
            queried_ids = [int(source_id) for source_id in sub_list]
            sources_dict = self.process_job(raw_results=raw_results, queried_ids=queried_ids, dr_num=dr_num)
            self.star_dict.update({gaia_id_int: sources_dict[gaia_id_int] for gaia_id_int in sources_dict.keys()})

if __name__ == '__main__':
    g = GaiaQuery(verbose=True)
    g.query_source(simbad_formatted_name_list=['Gaia DR3 2308678825796092800'], dr_num=3)
    print(g.star_dict)