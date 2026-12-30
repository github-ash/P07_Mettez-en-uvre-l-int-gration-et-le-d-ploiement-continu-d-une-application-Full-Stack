import { fakeAsync, flushMicrotasks, TestBed } from '@angular/core/testing';

import { OrganizationService } from './organization.service';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';

describe('OrganizationService', () => {
  let service: OrganizationService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule]
    });
    service = TestBed.inject(OrganizationService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('sends an absolute same-origin person URI when adding a member', fakeAsync(() => {
    const http = TestBed.inject(HttpTestingController);
    void service.addPerson(2, 1);
    flushMicrotasks();
    const request = http.expectOne({ method: 'PUT', url: '/api/organizations/2/persons' });
    expect(request.request.body).toBe(`${window.location.origin}/api/persons/1`);
    expect(request.request.headers.get('Content-Type')).toBe('text/uri-list');
    request.flush(null);
    flushMicrotasks();
    http.verify();
  }));
});
